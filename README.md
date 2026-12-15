# What Does FathomLine Do?

- When analyzing historical maritime archives for coastal navigation safety, massive volumes of raw hydrographic records are accumulated across decades of surveys. If mixed measurement units, sentinel zero values, corrupted numeric entries, and unstructured narrative remarks are not carefully audited and standardized, plotting wreck locations or calculating regional depth statistics becomes nearly impossible. Inspecting and cleaning thousands of legacy records manually across spreadsheets is highly inefficient and impractical.

- This is exactly where our **FathomLine** project comes into play. Designed as an end-to-end data cleaning, analytical storage, and interactive exploration pipeline powered by **Pandas**, **DuckDB**, and **Apache Parquet**, it processes raw archival CSV data from the **NOAA Automated Wreck and Obstruction Information System (`AWOIS`)** (`12,660` raw records) through **15 vectorized transformation steps**—eliminating slow Python row loops—and stores the curated outputs inside a local **DuckDB** database (`wrecks.duckdb`) alongside a compressed **Parquet** file (`cleaned_wrecks.parquet`).

- Moreover, beyond simply standardizing columns, the engine performs intelligent **Data Quality & Quarantine Guardrails** in the background by dynamically auditing physical bounds and unit provenance. Instead of blindly coercing ambiguous measurements, FathomLine masks sentinel `0` and `-1` depth codes to `NaN`, filters out corrupted chart-ID depth outliers (`> 2000` raw units, such as `depth = 12402` in New York Harbor), isolates **60 unverified-unit depth readings** into a dedicated `quarantine_units` table rather than guessing their conversion factor, and triggers proactive UI quality alerts upon execution.

- In addition to row-level reconciliation (`assert` verified) and analytical SQL aggregations (`GROUP BY`, `MEDIAN(depth_m)`), the system executes standalone **PyArrow Parquet** selective queries (`column projection` + `predicate pushdown`) and delivers a 4-tab **Streamlit & Plotly** web dashboard (`density_map`, `density_heatmap`, `box`, and step-impact bar charts) without requiring manual spreadsheet oversight.

---

## Repository Directory Map & Script Architecture

### The Root & `data/` Directory Files
*   **`app.py`**: This is the primary web pipeline entry point and main interactive dashboard. It builds the 4-tab **Streamlit** interface (`1. Raw Data`, `2. 15 Cleaning Steps`, `3. DuckDB & Parquet`, `4. Dashboard`), renders automated data-quality alert banners, displays quarantine tables, and serves interactive **Plotly** charts with live category filtering.
*   **`data/raw/wrecks.csv`**: The raw NOAA AWOIS historical dataset (`12,660` rows) containing coastal wrecks, obstructions, decimal-degree coordinates, sounding depths, measurement units, sinking years, and Coast Guard narrative remarks.
*   **`data/processed/.gitkeep`**: A Git placeholder file keeping the `data/processed/` directory tracked in the repository while generated runtime outputs (`cleaned_wrecks.parquet`, `wrecks.duckdb`) remain untracked.
*   **`CLEANING_REPORT.md`**: Contains the complete technical audit of all 6 manual inspection findings, the 15 vectorized cleaning steps, edge-case decisions (`0` vs. `NaN`, quarantine rules), row reconciliation, and visualization design rationale.
*   **`requirements.txt`**: Lists the exact Python dependencies (`pandas`, `duckdb`, `pyarrow`, `plotly`, `streamlit`) needed to run the pipeline and dashboard smoothly.
*   **`.gitignore`**: A Git configuration layer that programmatically marks Python cache folders (`__pycache__/`), virtual environments, and generated runtime data outputs (`data/processed/*.parquet`, `data/processed/*.duckdb`) as untracked so they never clutter our repository.
*   **`README.md`**: This current documentation guide, providing a technical breakdown of the system, repository layout, and step-by-step execution workflow.

### The `src/` Module Architecture
*   **`src/__init__.py`**: Marks `src` as a structured Python package so modules can be cleanly imported across the Streamlit application and standalone scripts.
*   **`src/clean.py`**: Serves as our pure vectorized ETL and data-quality engine. It defines the `StepLog` `@dataclass` and executes 15 loop-free `pandas` and `numpy` transformations—handling `snake_case` headers, mojibake repair (`ì`, `¿`), sentinel `NA` masking, `chart_clean` string preservation, coordinate validation, `0`/`-1` and `> 2000` depth masking, unit conversion (`fathom`/`feet` to `meters`), regex year/cause extraction from `history`, `vesselTerm` classification, deduplication (`123` duplicates removed), `assert` row reconciliation (`12,537` clean rows), and Parquet export.
*   **`src/database.py`**: Acts as our dedicated **DuckDB** Data Access Layer. It persists `wrecks`, `quarantine_units`, and `cleaning_steps` tables via `CREATE OR REPLACE TABLE` and executes read-only analytical SQL queries (`get_category_summary`, `get_cause_summary`) using `MEDIAN(depth_m)` and `GROUP BY`.
*   **`src/parquet_reader.py`**: Serves as our standalone **PyArrow Parquet** selective reader laboratory. It reads `cleaned_wrecks.parquet` using column projection (6 columns) and row-level predicate pushdown (`feature_category == 'Named Vessel'` and `depth_m >= 10.0`, returning `260` rows) without loading the entire table into memory.
*   **`src/charts.py`**: Encapsulates all **Plotly Express** visualization builders (`make_density_map`, `make_depth_year_heatmap`, `make_depth_box`, `make_steps_bar`), avoiding overplotting and mean skew through density contours, 2D binning, and median/IQR box plots.

### The `contributions/` Folder (Group Mandate Compliance)
As required by the official portfolio guidelines, this dedicated folder contains individual Markdown (`.md`) documentation logs tracking the team's distributed tasks:
*   **`YAVUZ_SELİM_DİLMEN_2509051036_yavuzdilmen.md`**: Designed the **DuckDB** analytical storage schema and SQL aggregation queries (`src/database.py`), and implemented the standalone **PyArrow** selective Parquet reader (`src/parquet_reader.py`) with column projection and row filtering.
*   **`HİLAL_ONAY_2609011056_nyx78.md`**: Worked on developing the 4-tab **Streamlit** pipeline application (`app.py`), implemented interactive **Plotly** visualizations (`src/charts.py`), data-quality alert banners, and live category filtering controls.
*   **`SEDANUR_BAYRAM_2509051037_sedabayram.md`**: Developed Steps 1–8 of `src/clean.py` by defining the `StepLog` dataclass, header normalization, mojibake/sentinel cleanup, `chart_clean` string preservation, coordinate validation, and `0`/`-1`/`12402` depth outlier masking.
*   **`ELİF_SU_İLERİ_2305041041_iamelfsu.md`**: Implemented Steps 9–15 of `src/clean.py` (`fathom`/`feet` conversion, 60-row quarantine isolation, regex year/cause extraction from `history`, `vesselTerm` classification, deduplication, and `assert` reconciliation), authored `CLEANING_REPORT.md`, and structured repository configuration files (`.gitignore`, `requirements.txt`, `README.md`).

---

## Step-by-Step Execution Workflow (How to Test & Run)

To evaluate the core vectorized cleaning pipeline, database persistence, selective Parquet reading, and interactive dashboard of **FathomLine**, follow these sequential terminal execution steps in your command-line environment (VS Code Terminal / PowerShell / Bash):

### Step 1: Install Required Dependencies
Ensure all required Python packages are installed in your active environment:
```bash
python -m pip install -r requirements.txt
```
*   **System Action:** Installs `pandas`, `duckdb`, `pyarrow`, `plotly`, and `streamlit` needed to run the pipeline and web application.

### Step 2: Verify Vectorized Cleaning & Row Reconciliation Offline
Before launching the web interface, execute the standalone cleaning verification command to audit row counts, quarantine isolation, and `.parquet` generation in memory:
```bash
python -c "from src.clean import run_cleaning_pipeline; raw, clean, quar, steps, alerts = run_cleaning_pipeline(); print('Raw:', len(raw), 'Clean:', len(clean), 'Quarantine:', len(quar)); print('\n'.join(alerts))"
```
*   **System Action:** Executes all 15 loop-free `pandas`/`numpy` steps on `data/raw/wrecks.csv`, enforces `assert len(df) + empty_removed + dedup_removed == len(raw_df)` (`12,537 + 0 + 123 = 12,660`), writes `data/processed/cleaned_wrecks.parquet`, and prints data-quality alerts to the terminal.

### Step 3: Test Selective Parquet Reading (Column Projection & Filtering)
Execute the standalone Parquet reader script to verify partial column and row filtering via PyArrow:
```bash
python src/parquet_reader.py
```
*   **System Action:** Reads only 6 required columns for records matching `feature_category == 'Named Vessel'` and `depth_m >= 10.0` (`260` rows) directly from `cleaned_wrecks.parquet` without loading the full dataset.

### Step 4: Launch the Interactive Web Pipeline & Dashboard
Start the 4-tab **Streamlit** application to inspect raw vs. cleaned records, audit all 15 cleaning steps, run **DuckDB** analytical summaries, and explore interactive **Plotly** charts:
```bash
python -m streamlit run app.py
```
*   **System Action:** Populates `data/processed/wrecks.duckdb` (`wrecks`, `quarantine_units`, `cleaning_steps`), surfaces top-level quality alert banners (`st.info`), and opens the interactive web interface in your browser.
