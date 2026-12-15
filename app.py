from pathlib import Path
import pandas as pd
import streamlit as st

from src.charts import (
    make_density_map,
    make_depth_box,
    make_depth_year_heatmap,
    make_steps_bar,
)
from src.clean import run_cleaning_pipeline
from src.database import get_category_summary, get_cause_summary, save_to_duckdb

st.set_page_config(page_title="FathomLine — NOAA Wrecks Pipeline", layout="wide")
st.title("FathomLine: NOAA Wrecks & Obstructions Data Pipeline")

uploaded = st.sidebar.file_uploader("Upload a CSV with the same schema", type=["csv"])
raw_target = Path("data/raw/wrecks.csv")
if uploaded is not None:
    raw_target.parent.mkdir(parents=True, exist_ok=True)
    raw_target.write_bytes(uploaded.getvalue())

if not raw_target.exists():
    st.warning("Place the CSV at `data/raw/wrecks.csv` or upload it from the sidebar.")
    st.stop()

@st.cache_data(show_spinner="Running cleaning pipeline...")
def load_pipeline(path_str: str):
    raw_df, cleaned_df, quarantine_df, steps, alerts = run_cleaning_pipeline(path_str)
    steps_df = pd.DataFrame([s.__dict__ for s in steps])
    save_to_duckdb(cleaned_df, quarantine_df, steps_df)
    return raw_df, cleaned_df, quarantine_df, steps_df, alerts

raw_df, cleaned_df, quarantine_df, steps_df, alerts = load_pipeline(str(raw_target))

for msg in alerts:
    st.info(msg)

tab1, tab2, tab3, tab4 = st.tabs(
    ["1. Raw Data", "2. 15 Cleaning Steps", "3. DuckDB & Parquet", "4. Dashboard"]
)

with tab1:
    st.metric("Raw Rows", len(raw_df))
    st.dataframe(raw_df.head(50), use_container_width=True)

with tab2:
    st.dataframe(steps_df, use_container_width=True)
    st.plotly_chart(make_steps_bar(steps_df), use_container_width=True)
    with st.expander(f"Quarantined unconvertible depth rows ({len(quarantine_df)})"):
        st.dataframe(quarantine_df.head(50), use_container_width=True)

with tab3:
    st.subheader("DuckDB Summary by Feature Category")
    st.dataframe(get_category_summary(), use_container_width=True)
    st.subheader("DuckDB Summary by Reported Cause")
    st.dataframe(get_cause_summary(), use_container_width=True)
    st.caption("Parquet output saved to `data/processed/cleaned_wrecks.parquet`.")

with tab4:
    cats = sorted(cleaned_df["feature_category"].dropna().unique().tolist())
    chosen = st.multiselect("Feature category filter", cats, default=cats)
    filtered = cleaned_df[cleaned_df["feature_category"].isin(chosen)]

    c1, c2, c3 = st.columns(3)
    c1.metric("Cleaned Records", len(filtered))
    c2.metric("Verified Depth Count", int(filtered["depth_m"].notna().sum()))
    c3.metric("Unconvertible Unit Count", int(filtered["is_unconvertible_depth"].sum()))

    st.plotly_chart(make_density_map(filtered), use_container_width=True)
    left, right = st.columns(2)
    left.plotly_chart(make_depth_year_heatmap(filtered), use_container_width=True)
    right.plotly_chart(make_depth_box(filtered), use_container_width=True)
