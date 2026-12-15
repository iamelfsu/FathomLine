import pandas as pd
import plotly.express as px

def make_density_map(df: pd.DataFrame):
    geo = df.dropna(subset=["lat", "lon"])
    return px.density_map(
        geo,
        lat="lat",
        lon="lon",
        radius=10,
        zoom=3,
        map_style="carto-positron",
        hover_data=["display_name", "depth_m", "century"],
        title="Wreck and Obstruction Density Map (density instead of overplotted scatter)",
    )

def make_depth_year_heatmap(df: pd.DataFrame):
    sub = df.dropna(subset=["year_sunk_clean", "depth_m"])
    return px.density_heatmap(
        sub,
        x="year_sunk_clean",
        y="depth_m",
        nbinsx=30,
        nbinsy=25,
        color_continuous_scale="Viridis",
        labels={"year_sunk_clean": "Year Sunk", "depth_m": "Depth (m)"},
        title="Year Sunk vs. Verified Depth Density",
    )

def make_depth_box(df: pd.DataFrame):
    sub = df.dropna(subset=["depth_m"])
    return px.box(
        sub,
        x="feature_category",
        y="depth_m",
        points="outliers",
        labels={"feature_category": "Feature Category", "depth_m": "Depth (m)"},
        title="Depth Distribution by Category (median and IQR instead of mean)",
    )

def make_steps_bar(steps_df: pd.DataFrame):
    return px.bar(
        steps_df.sort_values("step_no", ascending=False),
        x="affected_rows",
        y="name",
        orientation="h",
        labels={"affected_rows": "Affected Rows / Cells", "name": "Cleaning Step"},
        title="Impact of the 15 Vectorized Cleaning Steps",
    )
