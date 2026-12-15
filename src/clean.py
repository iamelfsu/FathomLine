from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class StepLog:
    step_no: int
    name: str
    problem: str
    fix: str
    affected_rows: int
    nuance: str


def run_cleaning_pipeline(
    raw_path: str | Path = "data/raw/wrecks.csv",
    parquet_path: str | Path = "data/processed/cleaned_wrecks.parquet",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list[StepLog], list[str]]:
    sentinels = ["", " ", "—", "-", "--", "?", "N/A", "NA", "NONE", "NULL", "UNKNOWN", "UNK"]
    raw_df = pd.read_csv(raw_path, low_memory=False, na_values=sentinels)
    df = raw_df.copy()
    steps: list[StepLog] = []
    alerts: list[str] = []

    def record(no: int, name: str, problem: str, fix: str, affected: int, nuance: str) -> None:
        steps.append(StepLog(no, name, problem, fix, int(affected), nuance))

    # 1. Standardize headers to snake_case
    old_cols = list(df.columns)
    df.columns = (
        df.columns.str.strip()
        .str.replace(r"[^0-9a-zA-Z]+", "_", regex=True)
        .str.strip("_")
        .str.lower()
    )
    record(
        1,
        "Standardize column headers",
        "Mixed camelCase headers (vesselTerm, soundingTy, yearSunk, latitudeDD, longitudeD)",
        "Converted headers to lowercase snake_case with str.replace",
        int((pd.Series(old_cols) != pd.Series(list(df.columns))).sum()),
        "Prevents case-sensitivity bugs across pandas, DuckDB, and Parquet.",
    )

    # 2. Drop completely empty rows
    before_empty = len(df)
    df = df.dropna(how="all").copy()
    empty_removed = before_empty - len(df)
    record(
        2,
        "Drop completely empty rows",
        "Blank export rows with no populated fields",
        "Applied dropna(how='all')",
        empty_removed,
        "Rows missing only depth or year still retain valid coordinates and remarks.",
    )

    # 3. Repair mojibake artifacts and collapse whitespace in text columns
    text_cols = [c for c in ["vesselterm", "positionqu", "positionso", "soundingty", "history", "chart", "areaidenti"] if c in df.columns]
    cleaned_text = df[text_cols].apply(
        lambda s: s.astype("string")
        .str.replace("ì", " ", regex=False)
        .str.replace("¿", "'", regex=False)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )
    ws_fixed = int((cleaned_text != df[text_cols].astype("string")).fillna(False).any(axis=1).sum())
    df[text_cols] = cleaned_text
    record(
        3,
        "Clean encoding artifacts and whitespace",
        "Line-wrap mojibake ('ì', '¿') and multi-line whitespace inside history remarks",
        "Replaced stray glyphs and collapsed whitespace with vectorized regex",
        ws_fixed,
        "Preserves readable archive text for regex extraction and map tooltips.",
    )

    # 4. Normalize residual placeholder tokens to NA
    na_before = int(df.isna().sum().sum())
    lowered = df[text_cols].apply(lambda s: s.str.casefold())
    df[text_cols] = df[text_cols].mask(lowered.isin([s.casefold() for s in sentinels]), pd.NA)
    record(
        4,
        "Convert placeholder strings to NA",
        "Case variants such as 'Unknown', 'UNKNOWN', or whitespace-only cells",
        "Applied casefold + isin + mask with pd.NA",
        int(df.isna().sum().sum()) - na_before,
        "Prevents placeholder strings from inflating valid category counts.",
    )

    # 5. Clean chart identifiers (preserve alphanumeric suffix like 12326C)
    raw_chart = df["chart"].astype("string")
    df["chart_clean"] = raw_chart.str.replace(r"[^0-9A-Za-z]", "", regex=True).str.upper()
    df["chart_clean"] = df["chart_clean"].mask(df["chart_clean"].isin(["", "0"]), pd.NA)
    chart_fixed = int((df["chart_clean"].fillna("") != raw_chart.fillna("")).sum())
    record(
        5,
        "Sanitize nautical chart codes",
        "Stray backticks (e.g. '18474`'), '0' placeholders, and alphanumeric suffixes ('12326C')",
        "Kept chart_clean as string after stripping non-alphanumeric noise",
        chart_fixed,
        "Stored as string rather than integer so letter suffixes like '12326C' survive.",
    )

    # 6. Validate latitudeDD / longitudeD coordinates
    df["lat"] = pd.to_numeric(df["latitudedd"], errors="coerce")
    df["lon"] = pd.to_numeric(df["longituded"], errors="coerce")
    invalid_coord = (
        df["lat"].notna()
        & df["lon"].notna()
        & (
            ~df["lat"].between(-90, 90)
            | ~df["lon"].between(-180, 180)
            | ((df["lat"] == 0) & (df["lon"] == 0))
        )
    )
    df.loc[invalid_coord, ["lat", "lon"]] = np.nan
    record(
        6,
        "Validate geographic coordinates",
        "Potential out-of-range coordinates or (0, 0) placeholders",
        "Checked bounds with between() and nullified invalid pairs",
        int(invalid_coord.sum()),
        "Uses decimal-degree columns (latitudeDD, longitudeD) instead of noisy DMS text.",
    )

    # 7. Treat numeric 0 and negative depth sentinels as missing / datum-above-water
    depth_num = pd.to_numeric(df["depth"], errors="coerce")
    zero_or_neg_depth = depth_num.notna() & (depth_num <= 0)
    df["depth_raw_num"] = depth_num.mask(zero_or_neg_depth, np.nan)
    record(
        7,
        "Replace zero and negative depth codes with NaN",
        "Unmeasured depths are encoded as 0 (and drying heights as -1) in raw CSV",
        "Masked depth <= 0 to NaN instead of treating 0 as surface depth",
        int(zero_or_neg_depth.sum()),
        "Keeping 0 as a real depth would falsely show thousands of wrecks at 0 m.",
    )

    # 8. Flag chart-number-in-depth corruption (e.g., depth=12402 in NY Harbor)
    extreme_depth = df["depth_raw_num"] > 2000
    df.loc[extreme_depth, "depth_raw_num"] = np.nan
    record(
        8,
        "Quarantine corrupted chart-number depth outliers",
        "Entry error such as depth=12402 (matching a nautical chart ID) in shallow harbor water",
        "Masked values > 2000 raw units to NaN",
        int(extreme_depth.sum()),
        "Prevents a single misplaced chart ID from distorting depth scales and averages.",
    )

