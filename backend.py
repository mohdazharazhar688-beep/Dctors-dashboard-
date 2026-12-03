"""Backend data layer for the Doctor Analytics Dashboard.

All patient-level identifiers and contact details are excluded from dashboard outputs.
The app reads the SQLite database in read-only mode and computes aggregate analytics.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

DEFAULT_DB = Path(__file__).resolve().parent / "hims new.db"

# Columns intentionally excluded because they contain direct identifiers or contact data.
SENSITIVE_COLUMNS = {
    "patient_id", "fullname", "mobile", "email", "aadhaar", "address",
    "pincode", "emergency_name", "emergency_number", "policy_number",
    "password", "doctor_id",
}

CATEGORICAL_COLUMNS = [
    "gender", "marital_status", "area", "city", "state", "blood_group",
    "symptoms", "current_condition", "allergies", "previous_surgery",
    "family_history", "has_insurance", "insurance_provider", "department",
    "preferred_doctor",
]

NEON = ["#00F5D4", "#F15BB5", "#FEE440", "#9B5DE5", "#00BBF9",
        "#FB5607", "#80FFDB", "#FF70A6", "#B8F2E6"]


def load_data(db_path: str | Path = DEFAULT_DB) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Load patients and doctors from SQLite without exposing database writes."""
    path = Path(db_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Database not found: {path}. Place 'hims new.db' beside frontend.py."
        )
    uri = f"file:{path.resolve().as_posix()}?mode=ro"
    with sqlite3.connect(uri, uri=True) as conn:
        tables = pd.read_sql_query(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'",
            conn,
        )["name"].tolist()
        patients = (pd.read_sql_query('SELECT * FROM "patients"', conn)
                    if "patients" in tables else pd.DataFrame())
        doctors = (pd.read_sql_query('SELECT * FROM "doctors"', conn)
                   if "doctors" in tables else pd.DataFrame())
    return patients, doctors


def clean_patients(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize text fields and parse date/numeric fields for analytics."""
    data = df.copy()
    for col in data.select_dtypes(include="object").columns:
        data[col] = data[col].astype("string").str.strip()
        data[col] = data[col].replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})
    if "age" in data:
        data["age"] = pd.to_numeric(data["age"], errors="coerce")
    for col in ("created_at", "appointment_date", "insurance_validity"):
        if col in data:
            data[col] = pd.to_datetime(data[col], errors="coerce", dayfirst=False)
    if "gender" in data:
        data["gender"] = data["gender"].str.title()
    return data


def _count_people(df: pd.DataFrame) -> int:
    if "patient_id" in df:
        return int(df["patient_id"].nunique())
    return int(len(df))


def get_kpis(df: pd.DataFrame, doctors: pd.DataFrame) -> Dict[str, object]:
    """Compute headline KPIs aligned to the source notebook."""
    total = _count_people(df)
    age = pd.to_numeric(df.get("age", pd.Series(dtype=float)), errors="coerce")
    insured = df.get("has_insurance", pd.Series(dtype="object")).astype("string").str.lower()
    insurance_pct = float(insured.isin(["yes", "true", "1"]).mean() * 100) if len(insured) else 0.0
    duration = df.get("symptom_duration", pd.Series(dtype="object")).astype("string")
    days = pd.to_numeric(duration.str.extract(r"(\d+(?:\.\d+)?)", expand=False), errors="coerce")
    return {
        "Total patients": total,
        "Average age": round(float(age.mean()), 1) if age.notna().any() else "—",
        "Insurance coverage": f"{insurance_pct:.1f}%",
        "Insurance providers": int(df["insurance_provider"].nunique()) if "insurance_provider" in df else 0,
        "Departments": int(df["department"].nunique()) if "department" in df else 0,
        "Doctors": int(doctors["doctor_name"].nunique()) if "doctor_name" in doctors else (
            int(df["preferred_doctor"].nunique()) if "preferred_doctor" in df else 0
        ),
        "Avg. symptom duration": f"{days.mean():.1f} days" if days.notna().any() else "—",
    }


def categorical_distribution(df: pd.DataFrame, column: str) -> pd.DataFrame:
    if column not in df:
        return pd.DataFrame(columns=[column, "patients"])
    result = (df.groupby(column, dropna=False)
              .agg(patients=("patient_id", "nunique") if "patient_id" in df else (column, "size"))
              .reset_index())
    result[column] = result[column].fillna("Unknown").astype(str)
    return result.sort_values("patients", ascending=False)


def numeric_columns(df: pd.DataFrame) -> List[str]:
    cols = []
    for col in df.select_dtypes(include=np.number).columns:
        if col.lower() not in SENSITIVE_COLUMNS and not col.lower().endswith("_id"):
            cols.append(col)
    return cols


def categorical_columns(df: pd.DataFrame) -> List[str]:
    return [c for c in CATEGORICAL_COLUMNS if c in df.columns]


def build_dashboard_charts(df: pd.DataFrame) -> Dict[str, go.Figure]:
    """Create every chart family present or intended in the supplied notebook."""
    charts: Dict[str, go.Figure] = {}
    for col in categorical_columns(df):
        dist = categorical_distribution(df, col)
        fig = px.bar(
            dist, x=col, y="patients", color=col, text="patients",
            title=f"Patient distribution · {col.replace('_', ' ').title()}",
            color_discrete_sequence=NEON,
        )
        fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Unique patients")
        fig.update_traces(textposition="outside", cliponaxis=False)
        charts[f"distribution_{col}"] = fig

    # Geographic distribution by state (the source notebook's intended geo chart).
    if "state" in df:
        geo = categorical_distribution(df, "state")
        fig = px.scatter_geo(
            geo, locations="state", locationmode="country names",
            size="patients", color="state", hover_name="state",
            hover_data={"patients": True, "state": False},
            scope="asia", title="Patient footprint by state",
            color_discrete_sequence=NEON,
        )
        fig.update_geos(showland=True, landcolor="#151A2D", showcountries=True,
                        countrycolor="#30384F", showocean=True, oceancolor="#090D18")
        charts["geographic"] = fig

    # Department × allergy hierarchy.
    if {"department", "allergies"}.issubset(df.columns):
        sun = df.copy()
        sun["department"] = sun["department"].fillna("Unknown")
        sun["allergies"] = sun["allergies"].fillna("Unknown")
        sun = (sun.groupby(["department", "allergies"])
               .agg(patients=("patient_id", "nunique") if "patient_id" in sun else ("allergies", "size"))
               .reset_index())
        charts["sunburst"] = px.sunburst(
            sun, path=["department", "allergies"], values="patients",
            title="Department & allergy composition",
            color="department", color_discrete_sequence=NEON,
        )

    # Monthly and day-of-month patient trend charts.
    if "created_at" in df:
        dated = df.dropna(subset=["created_at"]).copy()
        if not dated.empty:
            dated["month"] = dated["created_at"].dt.to_period("M").astype(str)
            monthly = (dated.groupby("month")
                       .agg(patients=("patient_id", "nunique") if "patient_id" in dated else ("month", "size"))
                       .reset_index())
            fig = px.line(monthly, x="month", y="patients", markers=True,
                          title="Patient registrations · monthly",
                          color_discrete_sequence=[NEON[0]])
            fig.update_traces(line_width=3, marker_size=9)
            charts["monthly_trend"] = fig

            dated["day_of_month"] = dated["created_at"].dt.day
            daily = (dated.groupby("day_of_month")
                     .agg(patients=("patient_id", "nunique") if "patient_id" in dated else ("day_of_month", "size"))
                     .reset_index())
            fig = px.line(daily, x="day_of_month", y="patients", markers=True,
                          title="Registrations by day of month",
                          color_discrete_sequence=[NEON[1]])
            fig.update_traces(line_width=3, marker_size=9)
            charts["daily_trend"] = fig

    # Age bands and funnel from source notebook, with safe adaptive bins.
    if "age" in df and pd.to_numeric(df["age"], errors="coerce").notna().any():
        age = pd.to_numeric(df["age"], errors="coerce").dropna()
        labels = ["0–17", "18–29", "30–44", "45–59", "60+"]
        bins = [-np.inf, 17, 29, 44, 59, np.inf]
        band = pd.cut(age, bins=bins, labels=labels)
        age_dist = band.value_counts(sort=False).rename_axis("age_band").reset_index(name="patients")
        charts["age_funnel"] = px.funnel(
            age_dist, x="patients", y="age_band", title="Patient age-band funnel",
            color_discrete_sequence=[NEON[3]],
        )

    return charts


def build_eda_charts(df: pd.DataFrame) -> Dict[str, go.Figure]:
    """Build statistical EDA charts for distributions, spread and outlier detection."""
    charts: Dict[str, go.Figure] = {}
    for col in numeric_columns(df):
        values = pd.to_numeric(df[col], errors="coerce").dropna()
        if values.empty:
            continue
        charts[f"hist_{col}"] = px.histogram(
            x=values, nbins=min(30, max(5, int(np.sqrt(len(values)) * 2))),
            title=f"Distribution · {col}", labels={"x": col, "y": "Frequency"},
            color_discrete_sequence=[NEON[0]],
        )
        charts[f"box_{col}"] = px.box(
            x=values, points="all", title=f"Box plot & outliers · {col}",
            labels={"x": col}, color_discrete_sequence=[NEON[1]],
        )
        charts[f"violin_{col}"] = px.violin(
            x=values, box=True, points="all", title=f"Spread · {col}",
            labels={"x": col}, color_discrete_sequence=[NEON[3]],
        )
    return charts


def outlier_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for col in numeric_columns(df):
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        if len(s) < 4:
            rows.append({"Feature": col, "Valid values": len(s), "Lower fence": "—",
                         "Upper fence": "—", "Outliers": "Insufficient data"})
            continue
        q1, q3 = s.quantile([0.25, 0.75])
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        count = int(((s < lower) | (s > upper)).sum())
        rows.append({"Feature": col, "Valid values": len(s),
                     "Lower fence": round(float(lower), 2),
                     "Upper fence": round(float(upper), 2),
                     "Outliers": count})
    return pd.DataFrame(rows)


def data_quality_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for col in df.columns:
        rows.append({
            "Column": col,
            "Data type": str(df[col].dtype),
            "Missing": int(df[col].isna().sum()),
            "Missing %": round(float(df[col].isna().mean() * 100), 1),
            "Duplicate values": int(df[col].duplicated().sum()),
        })
    return pd.DataFrame(rows)
