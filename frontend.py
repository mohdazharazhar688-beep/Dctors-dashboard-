from pathlib import Path
import streamlit as st
import pandas as pd
import plotly.io as pio

from backend import (
    load_data, clean_patients, get_kpis, build_dashboard_charts,
    build_eda_charts, outlier_summary, data_quality_summary,
    categorical_columns, categorical_distribution, numeric_columns,
)

st.set_page_config(
    page_title="NOIR / MED · Doctor Analytics",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Visual system: charcoal canvas + neon cyan / magenta / violet ────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Space+Grotesk:wght@400;500;600;700&display=swap');
:root { --bg:#080B13; --panel:#101625; --line:#202B40; --cyan:#00F5D4;
        --pink:#F15BB5; --violet:#9B5DE5; --yellow:#FEE440; --muted:#8995AE; }
html, body, [data-testid="stAppViewContainer"] { background:var(--bg); color:#F3F6FF; }
[data-testid="stHeader"] { background:rgba(8,11,19,.92); }
[data-testid="stSidebar"] { background:#0D1220; border-right:1px solid var(--line); }
[data-testid="stSidebar"] * { color:#DCE5F8; }
h1,h2,h3,h4,p,span,label,div { font-family:'Space Grotesk',sans-serif; }
h1 { letter-spacing:-1.8px; font-weight:700; }
h2 { letter-spacing:-.6px; }
small,.mono { font-family:'DM Mono',monospace; }
.hero { padding:25px 28px; border:1px solid #24324A; border-radius:18px;
        background:radial-gradient(ellipse at 85% 10%,rgba(0,245,212,.13),transparent 40%),
                   linear-gradient(120deg,#11192A,#0C1220 70%); margin-bottom:22px; }
.eyebrow { color:var(--cyan); font:500 11px 'DM Mono'; letter-spacing:2.5px; }
.hero-title { font-size:36px; line-height:1.1; font-weight:700; margin:8px 0; }
.hero-sub { color:#9BA9C2; font-size:14px; }
.kpi { background:linear-gradient(145deg,#131D2F,#0D1422); border:1px solid #26334A;
       border-radius:15px; padding:17px 18px; min-height:112px; }
.kpi-label { color:#91A0BA; font:11px 'DM Mono'; text-transform:uppercase; letter-spacing:1px; }
.kpi-value { color:#F5F8FF; font-size:27px; font-weight:700; margin-top:9px; }
.kpi-accent { height:3px; width:35px; border-radius:9px; background:var(--cyan); margin-top:10px; }
.section-tag { color:var(--cyan); font:11px 'DM Mono'; letter-spacing:2px; margin-bottom:3px; }
div[data-testid="stMetric"] { background:#111A2A; border:1px solid #26334A; padding:15px; border-radius:14px; }
div[data-testid="stMetricLabel"] { color:#9BA9C2; }
.stTabs [data-baseweb="tab-list"] { gap:8px; border-bottom:1px solid #253148; }
.stTabs [data-baseweb="tab"] { background:#101625; border-radius:9px 9px 0 0; padding:10px 16px; }
.stTabs [aria-selected="true"] { color:var(--cyan) !important; border-bottom:2px solid var(--cyan); }
.stButton>button { background:#00F5D4; color:#071016; border:0; border-radius:9px; font-weight:700; }
div[data-testid="stDataFrame"] { border:1px solid #26334A; border-radius:12px; }
hr { border-color:#253148; }
footer { visibility:hidden; }
</style>
""", unsafe_allow_html=True)

PLOT_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Space Grotesk, sans-serif", color="#DCE5F8"),
    title_font=dict(size=16, color="#F5F8FF"),
    margin=dict(l=18, r=18, t=55, b=25),
    xaxis=dict(gridcolor="#202B40", zerolinecolor="#202B40"),
    yaxis=dict(gridcolor="#202B40", zerolinecolor="#202B40"),
    legend=dict(bgcolor="rgba(0,0,0,0)"),
)
def show_chart(fig, height=360):
    fig.update_layout(**PLOT_LAYOUT, height=height)
    fig.update_traces(hoverlabel=dict(bgcolor="#151F31", font_color="#FFFFFF"))
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

def card(label, value, accent):
    st.markdown(f"""<div class="kpi"><div class="kpi-label">{label}</div>
    <div class="kpi-value">{value}</div><div class="kpi-accent" style="background:{accent}"></div></div>""",
    unsafe_allow_html=True)

# Sidebar
st.sidebar.markdown("## ✦ NOIR / MED")
st.sidebar.caption("CLINICAL INTELLIGENCE SUITE")
db_file = Path(__file__).resolve().parent / "hims new.db"
st.sidebar.markdown("---")
st.sidebar.markdown("**DATA SOURCE**")
st.sidebar.code("hims new.db", language=None)
if st.sidebar.button("↻ Refresh data", use_container_width=True):
    st.cache_data.clear()
    st.rerun()
st.sidebar.markdown("---")
st.sidebar.caption("Aggregated analytics only · Patient identifiers are not displayed")

@st.cache_data(show_spinner="Connecting to hospital database…")
def get_data():
    p, d = load_data(db_file)
    return clean_patients(p), d

try:
    patients, doctors = get_data()
except Exception as exc:
    st.error(f"Could not load the database: {exc}")
    st.info("Place the supplied **hims new.db** file in the same folder as frontend.py.")
    st.stop()

if patients.empty:
    st.warning("The patients table is empty. Add records to the SQLite database to populate the dashboard.")
    st.stop()

kpis = get_kpis(patients, doctors)
charts = build_dashboard_charts(patients)
eda_charts = build_eda_charts(patients)

st.markdown("""
<div class="hero">
  <div class="eyebrow">HOSPITAL INFORMATION MANAGEMENT SYSTEM / ANALYTICS</div>
  <div class="hero-title">Doctor's <span style="color:#00F5D4">Command Center.</span></div>
  <div class="hero-sub">A live view of patient activity, clinical mix and exploratory data analysis.</div>
</div>
""", unsafe_allow_html=True)

# KPI row
st.markdown('<div class="section-tag">01 / PERFORMANCE SNAPSHOT</div>', unsafe_allow_html=True)
kpi_items = list(kpis.items())
cols = st.columns(4)
colors = ["#00F5D4", "#F15BB5", "#9B5DE5", "#FEE440", "#00BBF9", "#FB5607", "#80FFDB"]
for i, (label, value) in enumerate(kpi_items):
    with cols[i % 4]:
        card(label, value, colors[i % len(colors)])
    if i == 3:
        cols = st.columns(3)

st.markdown("---")
tab_overview, tab_clinical, tab_eda, tab_quality = st.tabs([
    "◈ Overview", "✚ Clinical insights", "⌁ Statistical EDA", "▤ Data quality"
])

with tab_overview:
    st.markdown('<div class="section-tag">02 / PATIENT ACTIVITY</div>', unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        if "monthly_trend" in charts: show_chart(charts["monthly_trend"])
        elif "age_funnel" in charts: show_chart(charts["age_funnel"])
        else: st.info("No registration dates available.")
    with b:
        if "daily_trend" in charts: show_chart(charts["daily_trend"])
        elif "geographic" in charts: show_chart(charts["geographic"])
        else: st.info("No daily trend data available.")
    c, d = st.columns(2)
    with c:
        if "geographic" in charts: show_chart(charts["geographic"], 420)
        else: st.info("State field is not available.")
    with d:
        if "age_funnel" in charts: show_chart(charts["age_funnel"], 420)
        else: st.info("Age data is not available.")
    if "sunburst" in charts:
        show_chart(charts["sunburst"], 430)

with tab_clinical:
    st.markdown('<div class="section-tag">03 / CLINICAL & DEMOGRAPHIC MIX</div>', unsafe_allow_html=True)
    available = categorical_columns(patients)
    preferred = ["department", "symptoms", "current_condition", "gender",
                 "blood_group", "allergies", "has_insurance", "preferred_doctor"]
    selected = [c for c in preferred if c in available]
    for start in range(0, len(selected), 2):
        left, right = st.columns(2)
        for col, column in zip((left, right), selected[start:start+2]):
            with col:
                key = f"distribution_{column}"
                if key in charts:
                    show_chart(charts[key], 350)
    with st.expander("Explore every categorical field"):
        chosen = st.selectbox("Choose a field", available, key="cat_explorer")
        dist = categorical_distribution(patients, chosen)
        st.dataframe(dist, use_container_width=True, hide_index=True)
        if not dist.empty:
            import plotly.express as px
            show_chart(px.pie(dist, names=chosen, values="patients", hole=.55,
                              title=f"{chosen.replace('_',' ').title()} · share"))

with tab_eda:
    st.markdown('<div class="section-tag">04 / DISTRIBUTION · DISPERSION · OUTLIERS</div>', unsafe_allow_html=True)
    st.write("Statistical exploration of numeric features using histograms, box plots, violin plots and the 1.5×IQR rule.")
    nums = numeric_columns(patients)
    if not nums:
        st.info("No numeric features are available for statistical EDA.")
    else:
        feature = st.selectbox("Select numeric feature", nums, key="eda_feature")
        hist_key, box_key, violin_key = f"hist_{feature}", f"box_{feature}", f"violin_{feature}"
        l, r = st.columns(2)
        with l:
            if hist_key in eda_charts: show_chart(eda_charts[hist_key], 380)
        with r:
            if box_key in eda_charts: show_chart(eda_charts[box_key], 380)
        if violin_key in eda_charts:
            show_chart(eda_charts[violin_key], 380)

        st.markdown("#### IQR outlier scan")
        outliers = outlier_summary(patients)
        st.dataframe(outliers, use_container_width=True, hide_index=True)
        s = pd.to_numeric(patients[feature], errors="coerce").dropna()
        if len(s) >= 4:
            q1, q3 = s.quantile([.25, .75])
            iqr = q3 - q1
            lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            flagged = s[(s < lower) | (s > upper)]
            st.caption(f"{feature}: lower fence = {lower:.2f} · upper fence = {upper:.2f} · "
                       f"{len(flagged)} flagged value(s) out of {len(s)} valid observations.")
            if len(flagged):
                st.warning("Potential outliers are statistical flags, not automatically data errors.")
        else:
            st.info("At least four valid observations are needed for a meaningful IQR outlier scan.")

        st.markdown("#### Numeric feature summary")
        summary = patients[nums].describe().T.reset_index(names="Feature")
        st.dataframe(summary, use_container_width=True)

with tab_quality:
    st.markdown('<div class="section-tag">05 / DATA QUALITY MONITOR</div>', unsafe_allow_html=True)
    quality = data_quality_summary(patients)
    q1, q2, q3 = st.columns(3)
    q1.metric("Patient rows", f"{len(patients):,}")
    q2.metric("Duplicate rows", f"{int(patients.duplicated().sum()):,}")
    q3.metric("Columns", f"{len(patients.columns):,}")
    st.dataframe(quality, use_container_width=True, hide_index=True)
    st.markdown("#### Doctor directory · aggregate metadata")
    if not doctors.empty:
        safe_doctors = doctors.drop(columns=["password", "doctor_id"], errors="ignore")
        st.dataframe(safe_doctors, use_container_width=True, hide_index=True)
    else:
        st.info("No doctors table records found.")

st.markdown("---")
st.caption("NOIR / MED · Doctor Analytics · Built with Streamlit + Plotly · Data is read-only")
