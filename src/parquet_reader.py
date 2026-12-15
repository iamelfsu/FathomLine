from pathlib import Path
import pandas as pd


def read_filtered_wrecks(
    parquet_path: str | Path = "data/processed/cleaned_wrecks.parquet",
    min_depth_m: float = 10.0,
    category: str = "Named Vessel",
) -> pd.DataFrame:
    selected_columns = [
        "display_name",
        "feature_category",
        "depth_m",
        "year_sunk_clean",
        "century",
        "cause_group",
    ]
    filters = [
        ("feature_category", "==", category),
        ("depth_m", ">=", min_depth_m),
    ]
    return pd.read_parquet(
        parquet_path,
        engine="pyarrow",
        columns=selected_columns,
        filters=filters,
    )


if __name__ == "__main__":
    subset = read_filtered_wrecks(min_depth_m=10.0, category="Named Vessel")
    print(f"Rows read: {len(subset)} | Columns: {list(subset.columns)}")
    print(subset.head(10).to_string(index=False))