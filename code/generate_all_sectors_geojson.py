"""
Merge sector-level GeoJSONs into a single FeatureCollection (all_sectors.geojson).
"""
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Set root directory for individual GeoJSON files
root_dir = PROJECT_ROOT / "data" / "sectors"

available_geojson = sorted(root_dir.rglob("*.geojson"))

if not available_geojson:
    raise FileNotFoundError(f"No GeoJSON files found under {root_dir}")

# Container for all sector features
all_features = []

# Iterate over all available sector GeoJSON files
for geojson_path in available_geojson:
    with open(geojson_path, "r", encoding="utf-8") as f:
        gj = json.load(f)
        all_features.extend(gj["features"])

# Merge into a single FeatureCollection
merged_geojson = {
    "type": "FeatureCollection",
    "features": all_features
}

# Save merged GeoJSON
output_path = PROJECT_ROOT / "data" / "map_data" / "all_sectors.geojson"
output_path.parent.mkdir(parents=True, exist_ok=True)
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(merged_geojson, f)

print(f"Loaded {len(available_geojson)} sector files.")
print(f" Merged GeoJSON saved to {output_path}")
