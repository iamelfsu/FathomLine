# Contribution Log — Sedanur Bayram (2509051037) · GitHub: @sedabayram

## Role
Data cleaning engineer for the first half of the FathomLine ETL pipeline: **Steps 1–8 of `src/clean.py` (lines 1–155)**.

I wrote lines 1–155 of `src/clean.py`: imports, the `StepLog` dataclass, the start of `run_cleaning_pipeline()` and Steps 1–8. The file continues from line 156 (Step 9 onward), written by Elif Su İleri.

## What I Built

| Step | Task | What it does |
|---|---|---|
| — | `StepLog` dataclass | Frozen `@dataclass` that records each step's number, name, problem, fix, affected row count and nuance. The app uses it to show the 15-step audit table and bar chart. |
| 1 | Header normalization | Converts mixed camelCase headers (`vesselTerm`, `soundingTy`, `yearSunk`, `latitudeDD`) to lowercase `snake_case` so pandas, DuckDB and Parquet all use the same names. |
| 2 | Empty row removal | Drops rows where every field is blank (`dropna(how="all")`). Rows missing only depth or year are kept. |
| 3 | Mojibake & whitespace cleanup | Repairs line-wrap artifacts (`ì` → space, `¿` → `'`) and collapses multi-line whitespace in text columns like `history`. |
| 4 | Placeholder → NA | Turns `Unknown`, `UNK`, `N/A`, `—`, `?` and similar tokens (case-insensitive) into real `NA` values so they don't count as categories. |
| 5 | `chart_clean` | Strips noise such as backticks (`18474\``) from chart IDs and keeps them as **strings**, so suffixes like `12326C` survive. `0` placeholders become `NA`. |
| 6 | Coordinate validation | Builds numeric `lat` / `lon` from the decimal-degree columns and nullifies out-of-range or `(0, 0)` pairs. |
| 7 | Depth sentinel masking | Treats `0` and `-1` depth codes as "not measured" (`NaN`) instead of real surface depth, so the map doesn't show thousands of wrecks at 0 m. |
| 8 | Corrupted depth outliers | Masks depths above `2000` raw units (e.g. `depth = 12402` in New York Harbor, which is actually a chart number) to `NaN`. |

## Design Decisions
- **Vectorized only:** every step uses pandas/numpy operations (`str.replace`, `mask`, `between`, `isin`); no Python row loops.
- **`0` ≠ shallow:** a depth of `0` in AWOIS means "unknown", so it is masked instead of plotted.
- **Strings for chart IDs:** converting to integers would destroy letter suffixes.
- **Mask, don't delete:** bad depths and coordinates become `NaN`, but the record stays, so row reconciliation in Step 15 still adds up (`12,537 + 0 + 123 = 12,660`).

## Files I Worked On
- `src/clean.py` — lines 1–155 (`StepLog` dataclass and Steps 1–8)
- `contributions/SEDANUR_BAYRAM_2509051037_sedabayram.md` — this log
