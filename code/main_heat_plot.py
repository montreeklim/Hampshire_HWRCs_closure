import pandas as pd
import numpy as np
from plotting import *

# === 1. Load data ===
result_path = "./own_results/assignments/Result_100%.xlsx"
sector_path = "./data/instances/Sector dataset.xlsx"

# Path for alternative scenario (e.g., 80% budget)
alt_result_path = "./own_results/assignments/Result_54%.xlsx"

# First sheet: user-to-facility distances
result_df = pd.read_excel(result_path, sheet_name=0)

# "Utilization Summary" sheet: facility utilization (100% budget)
utilization_df = pd.read_excel(result_path, sheet_name="Utilization Summary")

# "Utilization Summary" from alternative scenario (e.g., 80% budget)
alt_utilization_df = pd.read_excel(alt_result_path, sheet_name="Utilization Summary")

# Sector dataset: postcode sectors and metadata
sector_df = pd.read_excel(sector_path, sheet_name=0)

# === 2. Merge distance data with sector mapping ===
merged_df = result_df.merge(
    sector_df[["zipcode", "Postcode Sectors"]],
    left_on="user",
    right_on="zipcode",
    how="left"
)

# Prepare DataFrame for choropleth
plot_df = merged_df[["Postcode Sectors", "distance"]].rename(
    columns={"Postcode Sectors": "zipcode", "distance": "value"}
)

# === 3. Define bins for choropleth ===
bins = [0, 1, 2, 3, 4, 5, 6, 7, plot_df["value"].max()]

# === 4. Merge base and alternative utilization safely ===
util_merge = sector_df.merge(
    utilization_df[["facility", "utilization"]],
    left_on="zipcode",
    right_on="facility",
    how="left"
).merge(
    alt_utilization_df[["facility", "utilization"]],
    left_on="zipcode",
    right_on="facility",
    how="left",
    suffixes=("_base", "_alt")
)

util_merge["facility_name"] = sector_df["Facility name"]

# Calculate burden percentage = (alt - base) / alt * 100
# Only compute when alt_utilization exists and is non-zero
util_merge["burden_pct"] = np.where(
    (util_merge["utilization_alt"].notna()) & 
    (util_merge["utilization_alt"] != 0) & 
    (util_merge["utilization_base"].notna()),
    (util_merge["utilization_alt"] - util_merge["utilization_base"]) / util_merge["utilization_base"] * 100,
    np.nan
)

# === 5. Prepare facility points with burden percentage + facility name ===
points_df = util_merge.dropna(
    subset=["rc_centroid_lat", "rc_centroid_lon", "burden_pct", "facility_name"]
)

# Convert to tuples (lat, lon, burden_pct, name)
open_facility_locations = list(zip(
    points_df["rc_centroid_lat"],
    points_df["rc_centroid_lon"],
    points_df["burden_pct"],
    points_df["facility_name"]  # Name label for map
))


# === 6. Plot map ===
plotMap(
    df=plot_df,
    value_column="value",
    geojson_path="./data/map_data/all_sectors.geojson",
    boundary_path="./data/map_data/Counties_and_Unitary_Authorities_April_2019_Ultra_Generalised_Boundaries_EW_2022_1790725369940793023.geojson",
    output_file_name="./own_results/heat_maps/map_change_54%.html",  # Change output name for clarity
    bins=bins,
    open_facility_locations=open_facility_locations
)

