# Yavuz Selim Dilmen — 2509051036 — @yavuzdilmen

## My Contributions

### `src/database.py`
- Built the DuckDB storage layer that saves the pipeline outputs to `data/processed/wrecks.duckdb`.
- Created three tables: `wrecks` (cleaned records), `quarantine_units` (60 depth readings with unverified units), and `cleaning_steps` (log of the 15 cleaning steps).
- Used `CREATE OR REPLACE TABLE` so re-running the pipeline does not duplicate data.
- Wrote a read-only query helper (`query_duckdb`) and two summary queries:
  - `get_category_summary()`: record count, median depth, and unconvertible-depth count per feature category
  - `get_cause_summary()`: record count and median depth per sinking cause
- Used `MEDIAN` instead of `AVG` because depth values are skewed by a few very deep wrecks.

### `src/parquet_reader.py`
- Built a PyArrow reader for `cleaned_wrecks.parquet` that loads only the data it needs:
  - Column projection: reads only 6 columns
  - Predicate pushdown: filters rows while reading (`feature_category == "Named Vessel"` and `depth_m >= 10`)
- Returns 260 rows with the default settings.
- Can be run on its own with `python src/parquet_reader.py`.