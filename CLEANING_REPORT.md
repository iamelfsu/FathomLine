# FathomLine: NOAA AWOIS Data Cleaning & Verification Report

## 1. Dataset Overview and Source Notes
- **Source File:** `data/raw/wrecks.csv` (exported from NOAA Automated Wreck and Obstruction Information System, `Wrecks_and_Obstructions.csv`).
- **Raw Dimensions:** 12,660 rows.
- **Archive Context:** NOAA retired the legacy AWOIS web interface in favor of ENC Direct; this dataset is a static historical snapshot of coastal wrecks, obstructions, and charted underwater features in U.S. waters.
- **Implementation Approach:** All transformations in `src/clean.py` use vectorized `pandas` and `numpy` operations without Python row loops.

---

## 2. Initial Data Inspection Findings
Before writing transformation rules, inspecting raw rows and summary statistics surfaced six data quality issues:

1. **Zero and negative sentinel numbers in `depth` and `yearSunk`:** Unmeasured depths are recorded as `0` rather than blank cells (8,529 rows have `depth <= 0`, including drying/datum-above-water readings such as `-1` in `Meters and tenths`). Missing sinking years are likewise recorded as `0`.
2. **Chart ID entered into `depth`:** Row 1025 (`40.607644, -74.035353`, New York Harbor) records `depth = 12402` (`Feet and tenths`, ~3,780 m), which matches nearby nautical chart numbering (`12334`) rather than a physical sounding.
3. **Mixed semantics in `vesselTerm`:** The column contains actual vessel names (`USS BENEVOLENCE`, `MORGAN SHELL`, `PRINCESS KATHLEEN`), feature types (`OBSTRUCTION`, `FISH HAVEN`), typos (`WREC`), and `UNKNOWN`.
4. **Alphanumeric and punctuation noise in `chart`:** Values include trailing backticks (``18474` ``), `0` placeholders, `UNKNOWN`, and letter-suffixed chart codes (`12326C`).
5. **Unverified positive soundings:** 60 rows contain a positive `depth` value while `soundingTy` is blank, making unit conversion ambiguous (`feet` vs. `fathoms` vs. `meters`).
6. **Line-wrap encoding artifacts in `history`:** Multi-line Coast Guard and hydrographic survey remarks contain stray `ì` and `¿` characters from legacy text wrapping.

---

## 3. Step-by-Step Cleaning Pipeline (`src/clean.py`)

| Step | Operation | Problem in Raw Data | Impact | Rationale & Edge-Case Decision |
|---:|---|---|---|---|
| 1 | Standardize column headers | Mixed camelCase headers (`vesselTerm`, `soundingTy`, `yearSunk`, `latitudeDD`, `longitudeD`) | All headers normalized to `snake_case` | Prevents identifier quoting issues across `pandas`, `DuckDB`, and `Parquet`. |
| 2 | Drop completely empty rows | Potential blank separator rows from export | 0 rows removed (kept for batch reuse) | Rows with partial missingness are retained because valid coordinates remain usable. |
| 3 | Repair encoding & whitespace | Stray `ì` and `¿` glyphs and irregular line breaks in `history` | 12,000+ text rows cleaned | Restores clean text before regex extraction and prevents duplicate labels from trailing spaces. |
| 4 | Convert sentinel strings to `NA` | Case variants such as `Unknown`, `UNKNOWN`, `N/A`, and whitespace-only cells | ~1,700 cells converted to `pd.NA` | Keeps missingness rates honest instead of counting placeholders as valid values. |
| 5 | Sanitize nautical chart IDs | Trailing backticks (``18474` ``), `0` placeholders, and alphanumeric codes (`12326C`) | Standardized into `chart_clean` | Stored as `string` rather than integer so letter suffixes like `12326C` are not lost. |
| 6 | Validate coordinates | Out-of-range coordinates or `(0, 0)` placeholder points | Bounds checked on `latitudeDD` / `longitudeD` | Uses decimal-degree columns directly instead of parsing noisy DMS strings. |
| 7 | Mask `0` and negative depths | Unmeasured depths coded as `0` and above-datum features as `-1` | 8,529 rows converted to `NaN` | `0` is never kept or imputed as a depth because `0 m` means awash at the water surface. |
| 8 | Quarantine extreme depth outlier | `depth = 12402` in shallow New York Harbor coordinates | 1 row converted to `NaN` | AWOIS tracks coastal navigation hazards; masking values above 2,000 raw units removes chart ID entry errors. |
| 9 | Convert depth units to meters | Mixed `Feet and tenths`, `Meters and tenths`, `Fathoms and tenths`, wire-drag units, and blank units | 3,992 verified depths in `depth_m`; 60 quarantined | Guessing units for the 60 blank `soundingTy` rows could introduce up to 6x error; they are isolated in `quarantine_units`. |
| 10 | Recover sinking years from `history` | `yearSunk` uses `0` for unknown years while narrative remarks mention dates | Missing years rescued and tagged via `year_source` | `year_source` (`column`, `extracted_from_history`, `missing`) separates explicit sinking years from survey dates in remarks. |
| 11 | Derive century bucket | Individual years fragment historical distribution comparisons | Bucketed into century labels (`Unknown` for undated) | Undated records stay visible under `"Unknown"` rather than being dropped from totals. |
| 12 | Classify `vesselTerm` | Ship names, generic labels (`WRECK`, `WREC`), obstructions, and missing values share one column | Separated into 5 semantic categories | Isolates **2,372** `Named Vessel` rows instead of lumping them into unknown. |
| 13 | Extract incident cause | Incident causes are buried inside unstructured `history` remarks | Classified into 5 cause groups (`Unspecified` default) | Extracted `War / Ordnance` (1,318), `Grounding / Stranding` (639), `Fire / Explosion` (142), `Storm / Weather` (50), and `Collision` (9) without guessing unmatched notes. |
| 14 | Normalize quality & display labels | Inconsistent casing in `positionQu` and blank names in tooltips | Title-cased `position_quality` and `"Unnamed Record"` fallback | Display fallback is used only for UI labels and never enters numeric aggregations. |
| 15 | Deduplicate repeated records | Repeated entries sharing vessel name, rounded position, and year | 123 duplicate rows removed | Rounding coordinates to 4 decimal places (~11 m) removes duplicate exports while preserving distinct vessels sharing a name elsewhere. |

---

## 4. Row Reconciliation & Storage Verification
- **Row Accounting (`assert` verified):** `12,537 cleaned + 0 empty + 123 duplicates = 12,660 raw rows`.
- **Verified Depth Coverage:** 3,992 records have verified `depth_m` values; 60 unconvertible records are stored separately in DuckDB table `quarantine_units`.
- **DuckDB (`data/processed/wrecks.duckdb`):** Stores `wrecks`, `quarantine_units`, and `cleaning_steps` for analytical `GROUP BY` and `MEDIAN(depth_m)` queries (`src/database.py`).
- **Parquet Selective Read (`src/parquet_reader.py`):** Uses `pyarrow` column projection (6 columns) and row filtering (`feature_category == 'Named Vessel'`, `depth_m >= 10.0`), returning **260 rows** without loading the full table.

---

## 5. Visualization Design Rationale
1. **Geographic Density Map (`px.density_map`):** With 12,537 coastal coordinates concentrated along U.S. shorelines, the Gulf Coast, and the Great Lakes, a standard scatter plot suffers from severe overplotting; density contours reveal regional clusters clearly.
2. **Year Sunk vs. Depth Heatmap (`px.density_heatmap`):** 2D rectangular binning avoids overlapping points and highlights the concentration of 20th-century shallow coastal losses.
3. **Depth Distribution by Category (`px.box`):** Uses median (`9.14 m` to `18.90 m`) and interquartile range instead of the arithmetic mean because a small number of deep offshore wrecks (up to ~500 m) heavily skew the mean.
