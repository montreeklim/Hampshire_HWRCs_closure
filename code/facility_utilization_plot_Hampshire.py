"""
Generate facility utilization plots for Hampshire HWRC closure results.

Inputs:
  - data/instances/Sector dataset.xlsx   — zone attributes (population, capacity, coords)
  - results/assignments/<assignment>.xlsx — solver output (user, facility, distance, ...)

Output:
    - results/heat_maps/<assignment>_utilization_map.png
"""

import argparse
import os

import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib import colorbar as mpl_colorbar
from matplotlib import colors as mpl_colors
import pandas as pd

parser = argparse.ArgumentParser(description="Hampshire facility utilization plot.")
parser.add_argument(
    "--assignment",
    default="results/assignments/assignment_budget_25_of_26.xlsx",
    help="Path to assignment Excel file",
)
parser.add_argument(
    "--sector_data",
    default="data/instances/Sector dataset.xlsx",
    help="Path to Sector dataset Excel file",
)
args = parser.parse_args()

script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

sector_path = os.path.join(script_dir, args.sector_data)
assignment_path = os.path.join(script_dir, args.assignment)
geojson_path = os.path.join(script_dir, "data", "map_data", "all_sectors.geojson")
boundary_path = os.path.join(
    script_dir,
    "data",
    "map_data",
    "Counties_and_Unitary_Authorities_April_2019_Ultra_Generalised_Boundaries_EW_2022_1790725369940793023.geojson",
)

assignment_stem = os.path.splitext(os.path.basename(assignment_path))[0]
output_dir = os.path.join(script_dir, "results", "heat_maps")
os.makedirs(output_dir, exist_ok=True)

LOCAL_BOUNDARY_NAMES = {"Hampshire", "Southampton", "Portsmouth"}
LOCAL_BOUNDARY_COL = "ctyua19nm"
UTIL_VMAX = 100.0


def _to_web_mercator(gdf):
    try:
        return gdf.to_crs(epsg=3857)
    except Exception:
        return gdf


def load_facility_utilization(sector_path, assignment_path):
    df = pd.read_excel(sector_path)
    df["population"] = pd.to_numeric(
        df["population"].astype(str).str.replace(",", "").str.strip(), errors="coerce"
    )
    df["capacity"] = pd.to_numeric(
        df["capacity"].astype(str).str.replace(",", "").str.strip(), errors="coerce"
    ).fillna(0)

    assignment_df = pd.read_excel(assignment_path)

    try:
        util_df = pd.read_excel(assignment_path, sheet_name="Utilization Summary")
        util_df = util_df[["facility", "utilization"]].copy()
        util_df["facility"] = pd.to_numeric(util_df["facility"], errors="coerce")
        util_df["utilization"] = pd.to_numeric(util_df["utilization"], errors="coerce")
        util_df = util_df.dropna(subset=["facility", "utilization"])
        util_df["facility"] = util_df["facility"].astype(int)
        util_map = dict(zip(util_df["facility"].tolist(), util_df["utilization"].tolist()))
    except Exception:
        open_fac_ids = assignment_df["facility"].unique().tolist()
        pop_by_fac = (
            assignment_df.merge(
                df[["zipcode", "population"]].rename(columns={"zipcode": "user"}),
                on="user",
                how="left",
            )
            .groupby("facility")["population"]
            .sum()
        )
        util_map = {}
        for fac_id in open_fac_ids:
            matches = df.loc[df["zipcode"] == fac_id]
            if matches.empty:
                continue
            row = matches.iloc[0]
            capacity = float(row["capacity"])
            pop = float(pop_by_fac.get(fac_id, 0))
            util_map[int(fac_id)] = (pop / capacity) if capacity > 0 else 0.0

    fac_rows = []
    open_fac_ids = list(util_map.keys())
    for fac_id in open_fac_ids:
        matches = df.loc[df["zipcode"] == fac_id]
        if matches.empty:
            continue
        row = matches.iloc[0]
        utilization = float(util_map.get(int(fac_id), 0.0) * 100.0)
        fac_rows.append(
            {
                "facility_id": fac_id,
                "name": str(row["Facility name"]) if pd.notna(row["Facility name"]) else f"Facility {fac_id}",
                "lat": float(row["rc_centroid_lat"]),
                "lon": float(row["rc_centroid_lon"]),
                "utilization": utilization,
            }
        )

    fac_df = pd.DataFrame(fac_rows)

    all_fac_ids = set(df.loc[df["capacity"] > 0, "zipcode"].tolist())
    closed_ids = all_fac_ids - set(open_fac_ids)
    closed_rows = []
    for fac_id in closed_ids:
        matches = df.loc[df["zipcode"] == fac_id]
        if matches.empty:
            continue
        row = matches.iloc[0]
        closed_rows.append(
            {
                "facility_id": fac_id,
                "name": str(row["Facility name"]) if pd.notna(row["Facility name"]) else f"Facility {fac_id}",
                "lat": float(row["rc_centroid_lat"]),
                "lon": float(row["rc_centroid_lon"]),
            }
        )

    closed_df = pd.DataFrame(closed_rows)
    return fac_df, closed_df


def make_static_map(fac_df, closed_df):
    try:
        sectors = gpd.read_file(geojson_path, engine="pyogrio")
    except Exception:
        sectors = gpd.read_file(geojson_path, engine="fiona")
    if sectors.crs and sectors.crs.to_string() != "EPSG:4326":
        sectors = sectors.to_crs(epsg=4326)

    gdf_pts = _to_web_mercator(
        gpd.GeoDataFrame(
            fac_df,
            geometry=gpd.points_from_xy(fac_df["lon"], fac_df["lat"]),
            crs="EPSG:4326",
        )
    )
    closed_gdf = None
    if not closed_df.empty:
        closed_gdf = _to_web_mercator(
            gpd.GeoDataFrame(
                closed_df,
                geometry=gpd.points_from_xy(closed_df["lon"], closed_df["lat"]),
                crs="EPSG:4326",
            )
        )

    boundary_gdf = None
    if os.path.exists(boundary_path):
        try:
            raw = gpd.read_file(boundary_path, engine="fiona")
            raw = raw[raw[LOCAL_BOUNDARY_COL].isin(LOCAL_BOUNDARY_NAMES)]
            if not raw.empty:
                if raw.crs and raw.crs.to_string() != "EPSG:4326":
                    raw = raw.to_crs(epsg=4326)
                boundary_gdf = _to_web_mercator(raw[["geometry"]].copy())
        except Exception:
            pass

    sectors_3857 = _to_web_mercator(sectors.copy())
    fig, ax = plt.subplots(1, 1, figsize=(12, 12), constrained_layout=True)
    ax.set_facecolor("#dceaf5")

    if not sectors_3857.empty:
        # Subtle land mask to provide map context without competing with utilization colors.
        land_mask = sectors_3857[["geometry"]].dissolve()
        land_mask.plot(ax=ax, facecolor="#f6f3ea", edgecolor="none", alpha=1.0)
        sectors_3857.boundary.plot(ax=ax, color="#b8b8b8", linewidth=0.25, alpha=0.45)

    util_cmap = plt.get_cmap("OrRd")
    util_norm = mpl_colors.Normalize(vmin=0.0, vmax=UTIL_VMAX)

    if closed_gdf is not None and len(closed_gdf) > 0:
        closed_gdf.plot(
            ax=ax,
            color="#808080",
            markersize=180,
            edgecolor="white",
            linewidth=2.0,
            alpha=0.7,
        )

    gdf_pts.plot(
        ax=ax,
        column="utilization",
        cmap=util_cmap,
        norm=util_norm,
        markersize=180,
        edgecolor="white",
        linewidth=2.0,
        alpha=0.95,
    )

    ax.set_axis_off()

    cbar_ax = fig.add_axes((0.40, 0.86, 0.50, 0.02))
    cb = mpl_colorbar.ColorbarBase(cbar_ax, cmap=util_cmap, norm=util_norm, orientation="horizontal")
    cb.set_label("Facility Utilization (%)")
    cbar_ax.xaxis.set_label_position("top")

    png_path = os.path.join(output_dir, f"{assignment_stem}_utilization_map.png")
    fig.savefig(png_path, dpi=300)
    plt.close(fig)

    print(f"Static utilization map saved: {png_path}")
    print(f"  Open facilities: {len(fac_df)}  |  Closed: {len(closed_df)}")
    if not fac_df.empty:
        print(f"  Mean utilization: {fac_df['utilization'].mean():.2f}%")
        print(f"  Median utilization: {fac_df['utilization'].median():.2f}%")
        print(f"  Max utilization: {fac_df['utilization'].max():.2f}%")


if __name__ == "__main__":
    fac_df, closed_df = load_facility_utilization(sector_path, assignment_path)
    make_static_map(fac_df, closed_df)