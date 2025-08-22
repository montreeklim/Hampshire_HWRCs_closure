"""
Merge sector-level GeoJSONs into a single FeatureCollection (all_sectors.geojson).
"""
import json
import pandas as pd
import os

# Load sector list from Excel
# Read the sector dataset and extract the list of postcode sectors to include
sector_df = pd.read_excel("./data/instances/Sector dataset.xlsx")
sectors_to_use = set(sector_df["Postcode Sectors"].dropna().astype(str))

# Set root directory for individual GeoJSON files
root_dir = os.path.join(".", "data", "sectors")

# Container for all sector features
all_features = []

# Iterate over sectors and load matching GeoJSON
for sector in sectors_to_use:
    prefix = sector.split()[0]  # e.g., "SO16" is folder name
    geojson_path = os.path.join(root_dir, prefix, f"{sector}.geojson")
    if os.path.exists(geojson_path):
        with open(geojson_path, "r", encoding="utf-8") as f:
            gj = json.load(f)
            all_features.extend(gj["features"])
    else:
        print(f" File not found: {geojson_path}")

# Merge into a single FeatureCollection
merged_geojson = {
    "type": "FeatureCollection",
    "features": all_features
}

# Save merged GeoJSON
output_path = os.path.join(os.getcwd(), "data", "map_data", "all_sectors.geojson")
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(merged_geojson, f)

print(f" Merged GeoJSON saved to {output_path}")
