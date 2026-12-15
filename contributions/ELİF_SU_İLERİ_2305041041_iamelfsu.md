# My Contribution to FathomLine (`src/clean.py`, `README.md` & `CLEANING_REPORT.md`)

In our **FathomLine** project, I worked with **Sedanur Bayram** on **`src/clean.py`**, our cleaning engine. Sedanur wrote the first half (lines 1–155), and I continued from line 156 to the end. I also wrote the project's `README.md` and `CLEANING_REPORT.md`, and set up the repository files.

---

## What I Built & How I Implemented It

### 1. `src/clean.py` (from line 156)
* I wrote the second half of the cleaning pipeline using vectorized `pandas` code, logging each change with Sedanur's `StepLog` so it shows up in the app:
  * **Depth units:** Converted feet, fathoms and meters into one `depth_m` column. The 60 rows with no unit were moved to a separate `quarantine_units` table instead of guessing.
  * **Reading the `history` text:** Used regex to find missing sinking years and the cause of each wreck (e.g. `War / Ordnance`, `Collision`). I also grouped years into centuries.
  * **Categories and labels:** Split the messy `vesselTerm` column into 5 clear categories (like `Named Vessel`) and cleaned up labels for the dashboard.
  * **Duplicates and final check:** Removed 123 duplicate rows, added an `assert` to make sure no rows were lost (`12,537 + 0 + 123 = 12,660`), and saved the result as Parquet.

### 2. `CLEANING_REPORT.md`
* Wrote the report that explains our cleaning work: the 6 problems we found in the raw data, what each of the 15 steps does and why, the row count check, and why we chose each chart type.

### 3. `README.md` & Repository Setup
* Wrote the `README.md`, which explains what the project does, the folder structure, who did what, and how to run it step by step.
* Created `requirements.txt` with the needed packages and `.gitignore` to keep caches and generated files out of Git.

---

## Collaborating Across the Pipeline
Sedanur and I used the same column names and `StepLog` format so our two halves of `clean.py` work as one pipeline. I also checked with **Hilal Onay** and **Yavuz Selim Dilmen** that the columns I created worked with their dashboard and database code.
