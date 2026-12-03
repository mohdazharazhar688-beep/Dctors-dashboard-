# NOIR / MED — Doctor Analytics Dashboard

A black-theme Streamlit dashboard with neon accents, backed by the supplied HIMS SQLite database.

## Project structure

```text
doctor_neon_dashboard/
├── frontend.py          # Streamlit user interface
├── backend.py           # SQLite loading, data processing, KPIs and chart generation
├── hims new.db          # Supplied SQLite database
├── requirements.txt
└── README.md
```

## Run locally

1. Install Python 3.10 or newer.
2. Open a terminal in this project folder.
3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Start the dashboard:

   ```bash
   streamlit run frontend.py
   ```

5. Streamlit will print a local URL (usually http://localhost:8501).

## Dashboard sections

- **Overview:** KPI cards, monthly registrations, day-of-month trend, state footprint, age-band funnel and department/allergy sunburst.
- **Clinical insights:** categorical distributions for department, symptoms, condition, gender, blood group, allergies, insurance and doctor preference, plus an interactive field explorer.
- **Statistical EDA:** histograms, box plots with points, violin plots, descriptive statistics and IQR-based outlier scan.
- **Data quality:** missing-value and duplicate-value profile, column data types and doctor directory metadata.

The chart families follow the supplied `Doctor dashboard.ipynb`. Broken notebook expressions and inconsistent age/date column references were replaced with working implementations.

## Database

The app expects `hims new.db` beside `frontend.py`. It reads the database in read-only mode and does not modify records. To use another database, update `db_file` in `frontend.py` or the `DEFAULT_DB` path in `backend.py`.

The uploaded database currently contains 1,003 patient rows and 4 doctor rows. Statistical summaries and IQR outlier detection are calculated from the records currently in the database. IQR flags are exploratory indicators, not proof of erroneous clinical data.

## Privacy

Dashboard charts use aggregate counts and exclude direct identifiers/contact fields such as patient name, patient ID, mobile number, email, Aadhaar, address, policy number and doctor password. Do not expose this dashboard publicly without adding authentication, authorization, HTTPS and an appropriate privacy review.
# Dctors-dashboard-
