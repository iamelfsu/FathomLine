from pathlib import Path
import duckdb
import pandas as pd


def save_to_duckdb(
    cleaned_df: pd.DataFrame,
    quarantine_df: pd.DataFrame,
    steps_df: pd.DataFrame,
    db_path: str | Path = "data/processed/wrecks.duckdb",
) -> None:
    target = Path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(target)) as con:
        con.register("cleaned_view", cleaned_df)
        con.execute("CREATE OR REPLACE TABLE wrecks AS SELECT * FROM cleaned_view")
        con.register("quarantine_view", quarantine_df)
        con.execute("CREATE OR REPLACE TABLE quarantine_units AS SELECT * FROM quarantine_view")
        con.register("steps_view", steps_df)
        con.execute("CREATE OR REPLACE TABLE cleaning_steps AS SELECT * FROM steps_view")


def query_duckdb(sql: str, db_path: str | Path = "data/processed/wrecks.duckdb") -> pd.DataFrame:
    with duckdb.connect(str(db_path), read_only=True) as con:
        return con.execute(sql).df()


def get_category_summary(db_path: str | Path = "data/processed/wrecks.duckdb") -> pd.DataFrame:
    return query_duckdb(
        """
        SELECT feature_category,
               COUNT(*) AS record_count,
               ROUND(MEDIAN(depth_m), 2) AS median_depth_m,
               SUM(CASE WHEN is_unconvertible_depth THEN 1 ELSE 0 END) AS unconvertible_count
        FROM wrecks
        GROUP BY feature_category
        ORDER BY record_count DESC
        """,
        db_path=db_path,
    )


def get_cause_summary(db_path: str | Path = "data/processed/wrecks.duckdb") -> pd.DataFrame:
    return query_duckdb(
        """
        SELECT cause_group,
               COUNT(*) AS record_count,
               ROUND(MEDIAN(depth_m), 2) AS median_depth_m
        FROM wrecks
        GROUP BY cause_group
        ORDER BY record_count DESC
        """,
        db_path=db_path,
    )