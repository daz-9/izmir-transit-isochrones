"""Build planned transit layers (M2 Buca-Fuar Izmir Metro & IKCU IZBAN station) and compute their isochrones."""

import json
import math
import os
import time

import requests
import shapely
from shapely.geometry import shape
from shapely.ops import transform

import build_isochrones as bi

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
STREETS_DIR = os.path.join(DATA_DIR, "streets")

HEADERS = {
    "User-Agent": "IzmirTransitIsochroneMap/1.0 (https://github.com/daz-9/izmir-transit-isochrones)",
    "Accept": "application/json, text/plain, */*",
}

OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
]

# Exact OSM coordinates verified from osm_planned_raw.json and osm_transit_raw.json
PLANNED_M2_STATIONS = [
    ("Üçyol", [27.12220, 38.40622], "Stage 1 · Transfer to M1"),
    ("Zafertepe", [27.12975, 38.40231], "Stage 1"),
    ("General Asım Gündüz", [27.13193, 38.39717], "Stage 1"),
    ("Şirinyer", [27.14935, 38.39140], "Stage 1 · Transfer to İZBAN"),
    ("Buca Belediyesi", [27.16176, 38.38770], "Stage 1"),
    ("Çevik Bir Meydanı", [27.17079, 38.38303], "Stage 1"),
    ("Hasanağa Bahçesi", [27.17911, 38.38002], "Stage 1"),
    ("DEÜ Tınaztepe Kampüsü", [27.19170, 38.37623], "Stage 1"),
    ("Buca Koop.", [27.18253, 38.37086], "Stage 1"),
    ("Çamlıkule", [27.16717, 38.37084], "Stage 1"),
    ("Çamlıpınar", [27.15736, 38.36637], "Stage 2"),
    ("Gediz", [27.14928, 38.36055], "Stage 2"),
    ("Semt Garajı", [27.13707, 38.35454], "Stage 2"),
    ("Fuar İzmir", [27.12395, 38.34765], "Stage 2"),
]

# Midpoint of OSM platforms WAY 1306663613 & WAY 1306663614 ("Katip Çelebi" IZBAN)
PLANNED_IKCU_STATION = (
    "Katip Çelebi Üniversitesi (İKÇÜ)",
    [27.035844, 38.519140],
    "Planned İZBAN station",
)

# One-direction tunnel way IDs from osm_planned_raw.json (avoid double drawing twin tubes)
M2_LINE_WAY_IDS = {
    871731106: "M2 (Stage 1): Üçyol → Çamlıkule",
    1358321695: "M2 (Stage 2): Çamlıkule → Fuar İzmir",
}


def fetch_missing_streets():
    """Ensure full 1.55 km street coverage around Buca/DEÜ/Fuar İzmir and İKÇÜ."""
    extra_boxes = [
        ("streets_planned_buca.json", (38.332, 27.105, 38.418, 27.212)),
        ("streets_planned_ikcu.json", (38.502, 27.015, 38.536, 27.058)),
    ]
    walk_re = (
        "^(primary|primary_link|secondary|secondary_link|tertiary|tertiary_link|"
        "unclassified|residential|living_street|pedestrian|footway|path|steps|"
        "service|cycleway|track|corridor)$"
    )
    manifest_path = os.path.join(STREETS_DIR, "manifest.json")
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    updated = False
    for fname, (s, w, n, e) in extra_boxes:
        fp = os.path.join(STREETS_DIR, fname)
        if os.path.exists(fp) and os.path.getsize(fp) > 100:
            if fp not in manifest:
                manifest.append(fp)
                updated = True
            print(f"  [cached] {fname}")
            continue
        q = f"""
        [out:json][timeout:120];
        (
          way["highway"~"{walk_re}"]
             ["foot"!~"^(no|private|use_sidepath)$"]
             ["access"!~"^(no|private)$"]
             ["area"!="yes"]
             ({s:.5f},{w:.5f},{n:.5f},{e:.5f});
          way["highway"="pedestrian"]["area"="yes"]({s:.5f},{w:.5f},{n:.5f},{e:.5f});
        );
        (._;>;);
        out skel qt;
        """
        data = None
        for url in OVERPASS_URLS:
            try:
                print(f"  Fetching {fname} from {url}...")
                r = requests.post(url, data={"data": q}, headers=HEADERS, timeout=120)
                r.raise_for_status()
                data = r.json()
                break
            except Exception as exc:
                print(f"    Failed: {exc}")
                time.sleep(2)
        if data is None:
            raise RuntimeError(f"Could not fetch {fname}")
        with open(fp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        print(f"    Saved {len(data.get('elements', []))} elements to {fname}")
        if fp not in manifest:
            manifest.append(fp)
            updated = True

    if updated:
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)


def build_planned_geojsons():
    station_features = []
    for name, coords, note in PLANNED_M2_STATIONS:
        station_features.append({
            "type": "Feature",
            "properties": {
                "mode": "planned_m2",
                "name": name,
                "lines": [f"M2 (Under Construction) · {note}"],
                "planned": True,
            },
            "geometry": {"type": "Point", "coordinates": coords},
        })

    ikcu_name, ikcu_coords, ikcu_note = PLANNED_IKCU_STATION
    station_features.append({
        "type": "Feature",
        "properties": {
            "mode": "planned_ikcu",
            "name": ikcu_name,
            "lines": [f"İZBAN · {ikcu_note}"],
            "planned": True,
        },
        "geometry": {"type": "Point", "coordinates": ikcu_coords},
    })

    # Extract actual OSM M2 tunnel line geometries
    raw_planned = json.load(open(os.path.join(DATA_DIR, "osm_planned_raw.json"), encoding="utf-8"))
    line_features = []
    for el in raw_planned.get("elements", []):
        if el["type"] == "way" and el["id"] in M2_LINE_WAY_IDS:
            coords = [[pt["lon"], pt["lat"]] for pt in el.get("geometry", [])]
            if len(coords) >= 2:
                line_features.append({
                    "type": "Feature",
                    "properties": {
                        "osm_id": el["id"],
                        "mode": "planned_m2",
                        "name": M2_LINE_WAY_IDS[el["id"]],
                        "planned": True,
                    },
                    "geometry": {"type": "MultiLineString", "coordinates": [coords]},
                })

    with open(os.path.join(DATA_DIR, "planned_stations.geojson"), "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": station_features}, f, ensure_ascii=False)
    with open(os.path.join(DATA_DIR, "planned_lines.geojson"), "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": line_features}, f, ensure_ascii=False)

    print(f"Saved planned_stations.geojson ({len(station_features)} stations) and planned_lines.geojson ({len(line_features)} segments)")
    return station_features


def main():
    print("=== Step 1: Build planned stations & line GeoJSONs ===")
    planned_stations = build_planned_geojsons()

    print("\n=== Step 2: Ensure street coverage around M2 & IKCU ===")
    fetch_missing_streets()

    print("\n=== Step 3: Load street graph & snap planned stations ===")
    G, node_ids, xs, ys, node_xy, comp_size = bi.load_street_graph()
    snapped = bi.snap_stations(planned_stations, node_ids, xs, ys, comp_size)

    m2_nodes = {s["node"] for s in snapped if s["mode"] == "planned_m2"}
    ikcu_nodes = {s["node"] for s in snapped if s["mode"] == "planned_ikcu"}

    stats_path = os.path.join(DATA_DIR, "stats.json")
    with open(stats_path, "r", encoding="utf-8") as f:
        stats = json.load(f)

    stats["planned_station_counts"] = {
        "planned_m2": len(PLANNED_M2_STATIONS),
        "planned_ikcu": 1,
        "total": len(planned_stations),
    }
    stats["planned_area_km2"] = {}
    stats["with_planned_area_km2"] = {}
    stats["net_gain_km2"] = {}

    for minutes, cutoff_m in bi.CUTOFFS.items():
        buf_m = bi.BUFFER_RADIUS_M[minutes]
        print(f"\n=== Computing planned {minutes}-minute isochrones ({cutoff_m:.0f} m) ===")

        # Existing combined polygon projected to UTM
        existing_gj = json.load(open(os.path.join(DATA_DIR, f"isochrones_{minutes}min.geojson"), encoding="utf-8"))
        existing_all_feat = next(ft for ft in existing_gj["features"] if ft["properties"]["mode"] == "all")
        existing_all_utm = transform(bi.TO_UTM.transform, shape(existing_all_feat["geometry"]))
        existing_area = existing_all_feat["properties"]["area_km2"]

        m2_poly, m2_area = bi.build_isochrone_polygon(G, node_xy, m2_nodes, cutoff_m, buf_m)
        ikcu_poly, ikcu_area = bi.build_isochrone_polygon(G, node_xy, ikcu_nodes, cutoff_m, buf_m)

        planned_parts = [p for p in (m2_poly, ikcu_poly) if p is not None]
        planned_all_poly = shapely.union_all(planned_parts, grid_size=2.0).simplify(10.0, preserve_topology=True)
        planned_all_area = round(planned_all_poly.area / 1e6, 2)

        with_planned_poly = shapely.union_all([existing_all_utm, planned_all_poly], grid_size=2.0).simplify(10.0, preserve_topology=True)
        with_planned_area = round(with_planned_poly.area / 1e6, 2)
        net_gain = round(with_planned_area - existing_area, 2)

        # Pure NEW area not already covered by existing transit!
        new_only_poly = with_planned_poly.difference(existing_all_utm)
        new_only_area = round(new_only_poly.area / 1e6, 2)

        print(f"  [planned_m2   ] {m2_area:6.2f} km²")
        print(f"  [planned_ikcu ] {ikcu_area:6.2f} km²")
        print(f"  [planned_all  ] {planned_all_area:6.2f} km²")
        print(f"  [with_planned ] {with_planned_area:6.2f} km² (existing {existing_area:.2f} + net new {net_gain:.2f} km²)")

        features = [
            {
                "type": "Feature",
                "properties": {
                    "group": f"{minutes}min",
                    "minutes": minutes,
                    "distance_m": cutoff_m,
                    "mode": "planned_all",
                    "label": f"Planned (M2 + İKÇÜ) — {minutes} min walk",
                    "area_km2": planned_all_area,
                    "net_new_km2": new_only_area,
                },
                "geometry": bi.geom_to_wgs84(planned_all_poly),
            },
            {
                "type": "Feature",
                "properties": {
                    "group": f"{minutes}min",
                    "minutes": minutes,
                    "distance_m": cutoff_m,
                    "mode": "planned_new_only",
                    "label": f"New coverage from M2 + İKÇÜ — {minutes} min walk (+{new_only_area} km²)",
                    "area_km2": new_only_area,
                },
                "geometry": bi.geom_to_wgs84(new_only_poly),
            },
            {
                "type": "Feature",
                "properties": {
                    "group": f"{minutes}min",
                    "minutes": minutes,
                    "distance_m": cutoff_m,
                    "mode": "planned_m2",
                    "label": f"M2 Metro (planned) — {minutes} min walk",
                    "area_km2": m2_area,
                },
                "geometry": bi.geom_to_wgs84(m2_poly),
            },
            {
                "type": "Feature",
                "properties": {
                    "group": f"{minutes}min",
                    "minutes": minutes,
                    "distance_m": cutoff_m,
                    "mode": "planned_ikcu",
                    "label": f"İKÇÜ İZBAN (planned) — {minutes} min walk",
                    "area_km2": ikcu_area,
                },
                "geometry": bi.geom_to_wgs84(ikcu_poly),
            },
        ]

        out_path = os.path.join(DATA_DIR, f"isochrones_planned_{minutes}min.geojson")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump({"type": "FeatureCollection", "features": features}, f, ensure_ascii=False)
        print(f"  Saved {out_path}")

        stats["planned_area_km2"][str(minutes)] = {
            "planned_m2": m2_area,
            "planned_ikcu": ikcu_area,
            "planned_all": planned_all_area,
        }
        stats["with_planned_area_km2"][str(minutes)] = with_planned_area
        stats["net_gain_km2"][str(minutes)] = net_gain

    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2, ensure_ascii=False)
    print(f"\nUpdated {stats_path}")


if __name__ == "__main__":
    main()
