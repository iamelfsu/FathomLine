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

    # 9. Convert verified soundingTy units to meters and quarantine unverified units
    unit_src = df["soundingty"].astype("string").str.lower().fillna("")
    is_fathom = unit_src.str.contains("fathom", regex=False)
    is_feet = unit_src.str.contains("feet", regex=False)
    is_meter = unit_src.str.contains("meter", regex=False)
    df["depth_unit_std"] = np.select(
        [is_fathom, is_feet, is_meter],
        ["fathom", "feet", "meter"],
        default="unverified",
    )
    factor = np.select(
        [is_fathom, is_feet, is_meter],
        [1.8288, 0.3048, 1.0],
        default=np.nan,
    )
    df["depth_m"] = (df["depth_raw_num"] * factor).round(2)
    df["is_unconvertible_depth"] = df["depth_raw_num"].notna() & df["depth_m"].isna()
    record(
        9,
        "Convert soundingTy units to meters",
        "Mixed 'Feet and tenths', 'Meters and tenths', 'Fathoms and tenths', wire-drag units, and blank units",
        "Applied np.select (fathom*1.8288, feet*0.3048, meter*1.0); blank units left NaN",
        int((df["depth_raw_num"].notna() & (is_fathom | is_feet)).sum()),
        "Positive depths with blank soundingTy cannot be converted safely and are quarantined.",
    )

    # 10. Treat yearSunk == 0 as missing and recover 4-digit years from history
    raw_year = pd.to_numeric(df["yearsunk"], errors="coerce")
    col_year = raw_year.where(raw_year.between(1500, 2026), np.nan)
    hist_src = df["history"].astype("string").str.lower().fillna("")
    hist_year = pd.to_numeric(
        hist_src.str.extract(r"\b(1[6-9]\d{2}|20[0-2]\d)\b", expand=False),
        errors="coerce",
    )
    rescued_year = col_year.isna() & hist_year.notna()
    df["year_sunk_clean"] = col_year.fillna(hist_year)
    df["year_source"] = np.select(
        [col_year.notna(), rescued_year],
        ["column", "extracted_from_history"],
        default="missing",
    )
    record(
        10,
        "Replace yearSunk=0 and extract archive years",
        "Missing years are coded as 0 in yearSunk while dates appear inside history notes",
        "Converted 0 to NaN, extracted 4-digit years (1600-2026), and tagged year_source",
        int(rescued_year.sum()),
        "year_source separates explicit sinking years from survey/report years in history.",
    )

    # 11. Derive century bucket
    df["century"] = np.where(
        df["year_sunk_clean"].notna(),
        ((df["year_sunk_clean"] - 1) // 100 + 1).astype("Int64").astype("string") + "th c.",
        "Unknown",
    )
    record(
        11,
        "Derive century bucket",
        "Individual years fragment historical distribution plots",
        "Computed century via vectorized integer division",
        int(df["year_sunk_clean"].notna().sum()),
        "Undated records remain visible in the explicit 'Unknown' bucket.",
    )

    # 12. Classify vesselTerm properly (named vessels vs generic labels vs missing)
    vt_raw = df["vesselterm"].astype("string")
    vt_low = vt_raw.str.lower().fillna("")
    df["feature_category"] = np.select(
        [
            vt_raw.isna(),
            vt_low.str.contains(r"^wrec?ks?$", regex=True),
            vt_low.str.contains("obstruction|obstr", regex=True),
            vt_low.str.contains("fish haven|dump site|well|baseline|sdng", regex=True),
        ],
        [
            "Unnamed Wreck / Feature",
            "Generic Wreck Label",
            "Obstruction",
            "Charted Site / Structure",
        ],
        default="Named Vessel",
    )
    record(
        12,
        "Classify vesselTerm (named vessels vs generic labels)",
        "vesselTerm mixes actual ship names (e.g. USS BENEVOLENCE), typos ('WREC'), 'UNKNOWN', and 'OBSTRUCTION'",
        "Separated into 5 semantic categories using vectorized np.select", 
        int(df["feature_category"].eq("Named Vessel").sum()),
        "Preserves named vessels instead of lumping them into 'Other / Unknown'.",
    )

        # 13. Extract incident / feature cause from history remarks
    df["cause_group"] = np.select(
        [
            hist_src.str.contains(r"storm|gale|hurricane|weather", regex=True),
            hist_src.str.contains(r"collision|collided|rammed", regex=True),
            hist_src.str.contains(r"fire|burned|explosion|exploded", regex=True),
            hist_src.str.contains(r"torpedo|submarine|war|mine|bombed|ordnance", regex=True),
            hist_src.str.contains(r"grounded|aground|stranded|reef|shoal", regex=True),
        ],
        [
            "Storm / Weather",
            "Collision",
            "Fire / Explosion",
            "War / Ordnance",
            "Grounding / Stranding",
        ],
        default="Unspecified",
    )
    record(
        13,
        "Classify reported cause from history text",
        "Incident causes are embedded in unstructured Coast Guard and survey remarks",
        "Vectorized regex keyword rules into 5 cause groups",
        int((df["cause_group"] != "Unspecified").sum()),
        "Remarks without a clear cause stay 'Unspecified' instead of guessing.",
    )

    # 14. Normalize position quality and display name
    df["position_quality"] = df["positionqu"].astype("string").str.title().fillna("Unspecified")
    df["display_name"] = df["vesselterm"].astype("string").fillna("Unnamed Record")
    record(
        14,
        "Normalize position quality and display name",
        "Mixed case qualifiers and missing vessel names for map tooltips",
        "Standardized positionQu with str.title and added display-only fallback label",
        int(df["display_name"].eq("Unnamed Record").sum()),
        "Display fallback never alters numeric aggregations.",
    )

    # 15. Deduplicate repeated archive entries
    before_dedup = len(df)
    df["_lat_r"] = df["lat"].round(4)
    df["_lon_r"] = df["lon"].round(4)
    df = df.drop_duplicates(
        subset=["display_name", "_lat_r", "_lon_r", "year_sunk_clean"]
    ).drop(columns=["_lat_r", "_lon_r"])
    dedup_removed = before_dedup - len(df)
    record(
        15,
        "Deduplicate repeated archive records",
        "Duplicate entries sharing name, 4-decimal position, and year",
        "Applied drop_duplicates on display_name, rounded coordinates, and year",
        dedup_removed,
        "Keeps distinct vessels that share a name at different coordinates.",
    )

    assert len(df) + empty_removed + dedup_removed == len(raw_df), "Row reconciliation failed"

    unconv_cnt = int(df["is_unconvertible_depth"].sum())
    if unconv_cnt > 0:
        alerts.append(
            f"{unconv_cnt} positive depth readings lacked a verified soundingTy unit and were quarantined."
        )
    if int(extreme_depth.sum()) > 0:
        alerts.append(
            f"{int(extreme_depth.sum())} corrupted depth outlier(s) (>2000 raw units, e.g. chart ID 12402) were masked to NaN."
        )
    if int(zero_or_neg_depth.sum()) > 0:
        alerts.append(
            f"{int(zero_or_neg_depth.sum())} zero/negative depth sentinel values were converted to NaN."
        )
    if dedup_removed > 0:
        alerts.append(f"{dedup_removed} duplicate archive records were removed.")

    clean_cols = [
        "display_name",
        "feature_category",
        "cause_group",
        "position_quality",
        "chart_clean",
        "lat",
        "lon",
        "depth_raw_num",
        "depth_unit_std",
        "depth_m",
        "is_unconvertible_depth",
        "year_sunk_clean",
        "year_source",
        "century",
    ]
    cleaned_df = df[clean_cols].reset_index(drop=True)
    quarantine_df = cleaned_df.loc[cleaned_df["is_unconvertible_depth"]].reset_index(drop=True)

    parquet_out = Path(parquet_path)
    parquet_out.parent.mkdir(parents=True, exist_ok=True)
    cleaned_df.to_parquet(parquet_out, engine="pyarrow", index=False)

    return raw_df, cleaned_df, quarantine_df, steps, alerts
