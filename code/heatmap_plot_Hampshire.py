"""
Generate heatmap plots for Hampshire HWRC facility location results.

Inputs:
  - data/instances/Sector dataset.xlsx   — zone attributes (population, capacity, coords)
  - results/assignments/<assignment>.xlsx — solver output (user, facility, distance, ...)

Outputs:
  - results/heat_maps/<assignment>_map.html   (Folium interactive, optional)
  - results/heat_maps/<assignment>_map.pdf    (static Matplotlib choropleth)
"""

import argparse
import os
import json

import pandas as pd
import numpy as np
import geopandas as gpd
import folium
import matplotlib.pyplot as plt
from matplotlib import colorbar as mpl_colorbar
from matplotlib import colors as mpl_colors
from adjustText import adjust_text

# ── CLI ──────────────────────────────────────────────────────────────────────
parser = argparse.ArgumentParser(description="Hampshire heatmap plots.")
parser.add_argument(
    "--assignment",
    default="results/assignments/assignment_budget_21_of_26.xlsx",
    help="Path to assignment Excel file",
)
parser.add_argument(
    "--sector_data",
    default="data/instances/Sector dataset.xlsx",
    help="Path to Sector dataset Excel file",
)
parser.add_argument(
    "--no_folium", action="store_true", help="Skip Folium HTML output"
)
args = parser.parse_args()

# ── Paths ────────────────────────────────────────────────────────────────────
# Get project root (parent of the code/ directory)
script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

sector_path    = os.path.join(script_dir, args.sector_data)
assignment_path = os.path.join(script_dir, args.assignment)
geojson_path   = os.path.join(script_dir, "data", "map_data", "all_sectors.geojson")
boundary_path  = os.path.join(
    script_dir, "data", "map_data",
    "Counties_and_Unitary_Authorities_April_2019_Ultra_Generalised_Boundaries_EW_2022_1790725369940793023.geojson"
)

assignment_stem = os.path.splitext(os.path.basename(assignment_path))[0]
output_dir = os.path.join(script_dir, "results", "heat_maps")
os.makedirs(output_dir, exist_ok=True)

# ── Constants ─────────────────────────────────────────────────────────────────
DISTANCE_UNIT   = "miles"
MAP_CENTER      = [51.0, -1.3]
DISTANCE_VMAX   = 15.0          # values above 15 miles map to the same top colour
DISTANCE_BINS   = [0, 5, 10, 15, 20, 25, 30, 35]
LOCAL_BOUNDARY_NAMES = {"Hampshire", "Southampton", "Portsmouth"}
LOCAL_BOUNDARY_COL   = "ctyua19nm"
GENERATE_FOLIUM_HTML = not args.no_folium

# ── 1. Load data ──────────────────────────────────────────────────────────────
df = pd.read_excel(sector_path)
df["population"] = pd.to_numeric(
    df["population"].astype(str).str.replace(",", "").str.strip(), errors="coerce"
)
df["capacity"] = pd.to_numeric(
    df["capacity"].astype(str).str.replace(",", "").str.strip(), errors="coerce"
).fillna(0)

assignment_df = pd.read_excel(assignment_path)
# Expected columns: user, facility, distance  (distance already in miles)

# ── 2. Per-sector mean distance ───────────────────────────────────────────────
# Each row in assignment_df is one user zone → one facility zone.
# Merge in the Postcode Sectors label from the sector dataset.
merged = assignment_df.merge(
    df[["zipcode", "Postcode Sectors"]].rename(columns={"zipcode": "user"}),
    on="user", how="left"
)
plot_df = merged.groupby("Postcode Sectors", as_index=False).agg(value=("distance", "mean"))

# Filter out sectors with no valid distance data (NaN values) and 
# sectors with unusually large geometries that appear to be data artifacts
plot_df = plot_df.dropna(subset=["value"])

max_dist = plot_df["value"].max()
if pd.isna(max_dist) or max_dist <= 0:
    max_dist = 1
bins = sorted(set(DISTANCE_BINS + [max(DISTANCE_BINS[-1], max_dist)]))

# ── 3. Facility utilization ───────────────────────────────────────────────────
open_fac_ids = assignment_df["facility"].unique().tolist()

pop_by_fac = assignment_df.merge(
    df[["zipcode", "population"]].rename(columns={"zipcode": "user"}),
    on="user", how="left"
).groupby("facility")["population"].sum()

fac_rows = []
for fac_id in open_fac_ids:
    row = df.loc[df["zipcode"] == fac_id].iloc[0]
    capacity = float(row["capacity"])
    pop = float(pop_by_fac.get(fac_id, 0))
    utilization = (pop / capacity * 100) if capacity > 0 else 0.0
    fac_rows.append({
        "facility_id": fac_id,
        "name": str(row["Facility name"]) if pd.notna(row["Facility name"]) else f"Facility {fac_id}",
        "lat": float(row["rc_centroid_lat"]),
        "lon": float(row["rc_centroid_lon"]),
        "utilization": utilization,
    })
fac_df = pd.DataFrame(fac_rows)

# Closed facilities (capacity > 0 but not open)
all_fac_ids = set(df.loc[df["capacity"] > 0, "zipcode"].tolist())
closed_ids = all_fac_ids - set(open_fac_ids)
closed_rows = []
for fac_id in closed_ids:
    row = df.loc[df["zipcode"] == fac_id].iloc[0]
    closed_rows.append({
        "facility_id": fac_id,
        "name": str(row["Facility name"]) if pd.notna(row["Facility name"]) else f"Facility {fac_id}",
        "lat": float(row["rc_centroid_lat"]),
        "lon": float(row["rc_centroid_lon"]),
    })
closed_df = pd.DataFrame(closed_rows)

# ── 5. Static Matplotlib map ──────────────────────────────────────────────────
def _to_web_mercator(gdf):
    try:
        return gdf.to_crs(epsg=3857)
    except Exception:
        return gdf


def make_static_map(plot_df, fac_df, closed_df):
    # Build sector polygon GeoDataFrame (pyogrio with fiona fallback, matching keen-euler)
    try:
        sectors = gpd.read_file(geojson_path, engine="pyogrio")
    except Exception:
        sectors = gpd.read_file(geojson_path, engine="fiona")
    if sectors.crs and sectors.crs.to_string() != "EPSG:4326":
        sectors = sectors.to_crs(epsg=4326)
    src_crs = sectors.crs
    gdf_poly = sectors[["sector", "geometry"]].merge(
        plot_df.rename(columns={"Postcode Sectors": "sector"}), on="sector", how="inner"
    )
    if not gdf_poly.empty:
        gdf_poly = _to_web_mercator(gpd.GeoDataFrame(gdf_poly, geometry="geometry", crs=src_crs))

    # Facility point GeoDataFrames
    gdf_pts = _to_web_mercator(
        gpd.GeoDataFrame(fac_df, geometry=gpd.points_from_xy(fac_df["lon"], fac_df["lat"]), crs="EPSG:4326")
    )
    closed_gdf = None
    if not closed_df.empty:
        closed_gdf = _to_web_mercator(
            gpd.GeoDataFrame(closed_df, geometry=gpd.points_from_xy(closed_df["lon"], closed_df["lat"]), crs="EPSG:4326")
        )

    # Load boundary (for extent reference only — not plotted, matching keen-euler)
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

    # Colour scales are fixed so the same value maps to the same colour across budgets.
    dist_cmap = plt.get_cmap("YlGnBu")
    dist_norm = mpl_colors.Normalize(vmin=0.0, vmax=DISTANCE_VMAX, clip=True)
    util_cmap = plt.get_cmap("OrRd")
    util_norm = mpl_colors.Normalize(vmin=0.0, vmax=100.0, clip=True)

    fig, ax = plt.subplots(1, 1, figsize=(12, 12), constrained_layout=True)
    ax.set_facecolor("#b0b0b0")

    # Distance heatmap layer
    if not gdf_poly.empty:
        gdf_poly.plot(ax=ax, column="value", cmap=dist_cmap, norm=dist_norm,
                      linewidth=0.0, edgecolor="none", alpha=1.0)

    # Facility point layers
    if closed_gdf is not None and len(closed_gdf) > 0:
        closed_gdf.plot(ax=ax, color="#808080", markersize=180,
                        edgecolor="white", linewidth=2.0, alpha=1.0)
    gdf_pts.plot(ax=ax, column="utilization", cmap=util_cmap, norm=util_norm,
                  markersize=180, edgecolor="white", linewidth=2.0, alpha=1.0)

    # Labels
    texts = []
    for x, y, name in zip(gdf_pts.geometry.x, gdf_pts.geometry.y, gdf_pts["name"]):
        texts.append(ax.text(x, y, str(name), fontsize=9, color="black",
                             bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="none", alpha=0.8),
                             ha="center"))
    if closed_gdf is not None and len(closed_gdf) > 0:
        for x, y, name in zip(closed_gdf.geometry.x, closed_gdf.geometry.y, closed_gdf["name"]):
            texts.append(ax.text(x, y, str(name), fontsize=9, color="#606060",
                                 bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="none", alpha=0.8),
                                 ha="center"))
    if texts:
        adjust_text(texts, ax=ax, arrowprops=dict(arrowstyle="->", color="gray", lw=0.5, alpha=0.5))

    ax.set_axis_off()

    # Colourbars
    cbar_ax1 = fig.add_axes((0.12, 0.93, 0.35, 0.02))
    cbar_ax2 = fig.add_axes((0.53, 0.93, 0.35, 0.02))
    cb1 = mpl_colorbar.ColorbarBase(cbar_ax1, cmap=dist_cmap, norm=dist_norm, orientation="horizontal")
    cb1.set_label(f"User to Facility Distance ({DISTANCE_UNIT})")
    cbar_ax1.xaxis.set_label_position("top")
    cb2 = mpl_colorbar.ColorbarBase(cbar_ax2, cmap=util_cmap, norm=util_norm, orientation="horizontal")
    cb2.set_label("Facility Utilization (%)")
    cbar_ax2.xaxis.set_label_position("top")

    pdf_path = os.path.join(output_dir, f"{assignment_stem}_map.pdf")
    fig.savefig(pdf_path, dpi=300)
    plt.close(fig)
    print(f"Static map saved: {pdf_path}")
    print(f"  Open facilities: {len(fac_df)}  |  Closed: {len(closed_df)}")
    print(f"  Mean distance: {plot_df['value'].mean():.2f} {DISTANCE_UNIT}")
    print(f"  Distance colour scale: 0 – {DISTANCE_VMAX:.0f} {DISTANCE_UNIT}")


make_static_map(plot_df, fac_df, closed_df)
