"""
Build all_sectors.geojson for Hampshire from real postcode-sector boundaries.

Real boundaries are taken from a source GeoJSON (--source_geojson) that contains
official UK postcode sector polygons with a 'sector' property (e.g. 'SO15 0').
For any sector in the Sector dataset that is not found in the source, a Voronoi
fallback polygon is generated from the sector centroid clipped to the
Hampshire/Southampton/Portsmouth boundary.

Usage:
    python build_hampshire_sector_geojson.py
    python build_hampshire_sector_geojson.py --source_geojson /path/to/real_sectors.geojson

Output:
    data/map_data/all_sectors.geojson
"""

import argparse
import json
from pathlib import Path
from typing import Optional

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import Voronoi
from shapely.geometry import Polygon, mapping
from shapely.ops import unary_union


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SECTOR_DATASET_PATH = PROJECT_ROOT / "data" / "instances" / "Sector dataset.xlsx"
BOUNDARY_PATH = (
    PROJECT_ROOT / "data" / "map_data"
    / "Counties_and_Unitary_Authorities_April_2019_Ultra_Generalised_Boundaries_EW_2022_1790725369940793023.geojson"
)
MERGED_OUTPUT_PATH = PROJECT_ROOT / "data" / "map_data" / "all_sectors.geojson"

# Default source: keen-euler all_sectors.geojson (real UK postcode sector boundaries)
_KEEN_EULER_DEFAULT = (
    PROJECT_ROOT.parent
    / "Quadratic_facility_location" / "fixed_versions" / ".claude" / "worktrees"
    / "keen-euler" / "data" / "map_data" / "all_sectors.geojson"
)


# ── Voronoi fallback ──────────────────────────────────────────────────────────

def _voronoi_finite_polygons_2d(vor: Voronoi, radius: Optional[float] = None):
    if vor.points.shape[1] != 2:
        raise ValueError("Requires 2D input")
    new_regions, new_vertices = [], vor.vertices.tolist()
    center = vor.points.mean(axis=0)
    if radius is None:
        radius = float(vor.points.ptp().max() * 2)
    all_ridges: dict = {}
    for (p1, p2), (v1, v2) in zip(vor.ridge_points, vor.ridge_vertices):
        all_ridges.setdefault(p1, []).append((p2, v1, v2))
        all_ridges.setdefault(p2, []).append((p1, v1, v2))
    for p1, region_idx in enumerate(vor.point_region):
        vertices = vor.regions[region_idx]
        if all(v >= 0 for v in vertices):
            new_regions.append(vertices)
            continue
        new_region = [v for v in vertices if v >= 0]
        for p2, v1, v2 in all_ridges[p1]:
            if v2 < 0:
                v1, v2 = v2, v1
            if v1 >= 0:
                continue
            tangent = vor.points[p2] - vor.points[p1]
            tangent /= np.linalg.norm(tangent)
            normal = np.array([-tangent[1], tangent[0]])
            midpoint = vor.points[[p1, p2]].mean(axis=0)
            direction = np.sign(np.dot(midpoint - center, normal)) * normal
            far_point = vor.vertices[v2] + direction * radius
            new_region.append(len(new_vertices))
            new_vertices.append(far_point.tolist())
        vs = np.asarray([new_vertices[v] for v in new_region])
        c = vs.mean(axis=0)
        angles = np.arctan2(vs[:, 1] - c[1], vs[:, 0] - c[0])
        new_region = [v for _, v in sorted(zip(angles, new_region))]
        new_regions.append(new_region)
    return new_regions, np.asarray(new_vertices)


def _voronoi_fallback_features(missing: list, sector_df: pd.DataFrame,
                                clip_geom) -> dict:
    """Generate Voronoi polygons for sectors not found in the source GeoJSON."""
    sub = sector_df[sector_df["sector"].isin(set(missing))].reset_index(drop=True)
    if sub.empty:
        return {}
    pts_gdf = gpd.GeoDataFrame(
        sub,
        geometry=gpd.points_from_xy(sub["centroid_lon"], sub["centroid_lat"]),
        crs="EPSG:4326",
    ).to_crs(epsg=3857)
    points_xy = np.column_stack([pts_gdf.geometry.x, pts_gdf.geometry.y])
    # Voronoi needs ≥4 points; pad with far-away dummies if needed
    while len(points_xy) < 4:
        points_xy = np.vstack([points_xy, [[1e8, 1e8]]])
    vor = Voronoi(points_xy)
    regions, vertices = _voronoi_finite_polygons_2d(vor)
    out = {}
    for idx in range(len(sub)):
        poly = Polygon(vertices[regions[idx]])
        if not poly.is_valid:
            poly = poly.buffer(0)
        clipped = poly.intersection(clip_geom)
        if clipped.is_empty:
            continue
        clipped_wgs84 = (
            gpd.GeoSeries([clipped], crs="EPSG:3857").to_crs(epsg=4326).iloc[0]
        )
        sector = str(sub.iloc[idx]["sector"])
        out[sector] = {
            "type": "Feature",
            "geometry": mapping(clipped_wgs84),
            "properties": {"mapit_code": sector.replace(" ", ""), "sector": sector},
        }
    return out


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source_geojson",
        default=str(_KEEN_EULER_DEFAULT),
        help="GeoJSON with real UK postcode sector boundaries (property key: 'sector')",
    )
    args = parser.parse_args()
    source_path = Path(args.source_geojson)

    # Load sector dataset
    sector_df = pd.read_excel(SECTOR_DATASET_PATH, sheet_name=0)
    sector_df["sector"] = (
        sector_df["Postcode Sectors"].astype(str).str.strip().str.upper()
    )
    sector_df = sector_df.drop_duplicates(subset=["sector"]).reset_index(drop=True)
    needed = set(sector_df["sector"])

    # Load real boundaries from source
    if not source_path.exists():
        print(f"[WARN] Source GeoJSON not found: {source_path}")
        print("[WARN] Falling back to Voronoi for all sectors.")
        source_lookup: dict[str, dict] = {}
    else:
        with open(source_path, encoding="utf-8") as f:
            src = json.load(f)
        source_lookup = {
            feat["properties"].get("sector", "").strip().upper(): feat
            for feat in src["features"]
            if feat["properties"].get("sector")
        }
        print(f"Loaded {len(source_lookup)} sectors from source: {source_path.name}")

    features = []
    missing = []

    for sector in sorted(needed):
        if sector in source_lookup:
            feat = dict(source_lookup[sector])
            feat["properties"] = dict(feat["properties"])
            feat["properties"]["sector"] = sector
            feat["properties"].setdefault("mapit_code", sector.replace(" ", ""))
            features.append(feat)
        else:
            missing.append(sector)

    if missing:
        print(f"[WARN] {len(missing)} sector(s) missing from source — using Voronoi fallback: {missing}")
        boundary_gdf = gpd.read_file(BOUNDARY_PATH)
        if boundary_gdf.crs and boundary_gdf.crs.to_string() != "EPSG:4326":
            boundary_gdf = boundary_gdf.to_crs(epsg=4326)
        boundary_gdf = boundary_gdf[
            boundary_gdf["ctyua19nm"].isin({"Hampshire", "Southampton", "Portsmouth"})
        ].to_crs(epsg=3857)
        clip_geom = unary_union(boundary_gdf.geometry)
        fallback = _voronoi_fallback_features(missing, sector_df, clip_geom)
        features.extend(fallback.values())
        unresolved = set(missing) - set(fallback)
        if unresolved:
            print(f"[WARN] Could not build any geometry for: {unresolved}")

    merged = {"type": "FeatureCollection", "features": features}
    MERGED_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(MERGED_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(merged, f)

    n_real = len(features) - len(missing)
    print(f"Built {len(features)} sector features ({n_real} real + {len(missing)} Voronoi fallback)")
    print(f"Written to: {MERGED_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
