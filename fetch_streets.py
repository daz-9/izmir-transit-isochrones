"""Fetch OSM walkable street network around Izmir transit stations (clustered bboxes)."""

import json
import math
import os
import time
import requests

OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

HEADERS = {
    "User-Agent": "IzmirTransitIsochroneMap/1.0 (https://github.com/local/izmir-isochrones)",
    "Accept": "application/json, text/plain, */*",
}

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
STREETS_DIR = os.path.join(DATA_DIR, "streets")

# Buffer around every station in km (1.55 km covers 15-min walk 1.2 km + snapping & detour margin)
BUFFER_KM = 1.55

WALKABLE_HIGHWAY_REGEX = (
    "^(primary|primary_link|secondary|secondary_link|tertiary|tertiary_link|"
    "unclassified|residential|living_street|pedestrian|footway|path|steps|"
    "service|cycleway|track|corridor)$"
)


def overpass_query(query: str, timeout: int = 180) -> dict:
    last_err = None
    for attempt in range(len(OVERPASS_URLS) * 2):
        url = OVERPASS_URLS[attempt % len(OVERPASS_URLS)]
        try:
            resp = requests.post(url, data={"data": query}, headers=HEADERS, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_err = exc
            print(f"    Failed ({url}): {exc}")
            time.sleep(3)
    raise RuntimeError(f"All Overpass endpoints failed: {last_err}")


def make_boxes(stations, buffer_km=BUFFER_KM):
    """Build merged bounding boxes around stations so we only download relevant streets."""
    dlat = buffer_km / 111.32
    boxes = []
    for ft in stations:
        lon, lat = ft["geometry"]["coordinates"]
        dlon = buffer_km / (111.32 * max(0.1, math.cos(math.radians(lat))))
        boxes.append([lat - dlat, lon - dlon, lat + dlat, lon + dlon])

    # Merge overlapping boxes (iterative until fixed point)
    merged = True
    while merged:
        merged = False
        out = []
        while boxes:
            a = boxes.pop(0)
            i = 0
            while i < len(boxes):
                b = boxes[i]
                # Check overlap
                if not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3]):
                    # Only merge if resulting box stays reasonably sized (< 0.14 deg ~ 15 km)
                    candidate = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    if (candidate[2] - candidate[0]) <= 0.14 and (candidate[3] - candidate[1]) <= 0.16:
                        a = candidate
                        boxes.pop(i)
                        merged = True
                        continue
                i += 1
            out.append(a)
        boxes = out
    return boxes


def fetch_box_split(box, idx_label, out_dir):
    """Fetch walkable streets for a bounding box; automatically split into quadrants if too big or fails."""
    cache_path = os.path.join(out_dir, f"streets_{idx_label}.json")
    if os.path.exists(cache_path) and os.path.getsize(cache_path) > 100:
        print(f"  [cached] {idx_label}")
        return [cache_path]

    s, w, n, e = box
    query = f"""
    [out:json][timeout:180];
    (
      way["highway"~"{WALKABLE_HIGHWAY_REGEX}"]
         ["foot"!~"^(no|private|use_sidepath)$"]
         ["access"!~"^(no|private)$"]
         ["area"!="yes"]
         ({s:.5f},{w:.5f},{n:.5f},{e:.5f});
      way["highway"="trunk"]["foot"="yes"]({s:.5f},{w:.5f},{n:.5f},{e:.5f});
      way["highway"="pedestrian"]["area"="yes"]({s:.5f},{w:.5f},{n:.5f},{e:.5f});
    );
    (._;>;);
    out skel qt;
    """
    print(f"  Fetching {idx_label}: ({s:.4f},{w:.4f},{n:.4f},{e:.4f})...")
    try:
        data = overpass_query(query, timeout=180)
        els = data.get("elements", [])
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        print(f"    Saved {len(els)} elements to {os.path.basename(cache_path)}")
        return [cache_path]
    except Exception as exc:
        # If box is still large, split into 2x2
        if (n - s) > 0.04 or (e - w) > 0.05:
            print(f"    Splitting {idx_label} due to error: {exc}")
            mlat = (s + n) / 2
            mlon = (w + e) / 2
            paths = []
            quads = [
                ((s, w, mlat, mlon), f"{idx_label}_sw"),
                ((s, mlon, mlat, e), f"{idx_label}_se"),
                ((mlat, w, n, mlon), f"{idx_label}_nw"),
                ((mlat, mlon, n, e), f"{idx_label}_ne"),
            ]
            for qb, ql in quads:
                paths.extend(fetch_box_split(qb, ql, out_dir))
            return paths
        raise


def main():
    os.makedirs(STREETS_DIR, exist_ok=True)
    stations_path = os.path.join(DATA_DIR, "stations.geojson")
    with open(stations_path, "r", encoding="utf-8") as f:
        stations = json.load(f)["features"]

    boxes = make_boxes(stations)
    print(f"Stations: {len(stations)} -> {len(boxes)} walkable street query boxes")

    manifest = []
    for i, box in enumerate(boxes):
        paths = fetch_box_split(box, f"b{i:02d}", STREETS_DIR)
        manifest.extend(paths)

    with open(os.path.join(STREETS_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"\nDone. Total street cache files: {len(manifest)}")


if __name__ == "__main__":
    main()
