"""Parse raw OSM transit elements into clean, deduplicated stations.geojson and lines.geojson."""

import json
import math
import os
from collections import Counter, defaultdict

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

# Deduplication distance thresholds (meters) per mode when merging directional stops/platforms
DEDUP_RADIUS_M = {
    "metro": 200,
    "urban_rail": 250,
    "tram": 110,
    "ferry": 180,
}

IGNORE_ROUTE_KEYWORDS = [
    "midilli", "lesvos", "samos", "sakız", "chios", "kos", "rodos", "rhodes",
    "marmaris", "bozcaada", "gökçeada", "ayvalık", "mavi tren", "ekspresi",
    "ege ekspresi", "regional", "intercity",
    "χίος", "πειραιάς", "θεσσαλονίκη", "hellenic seaways", "blue star",
    "uzunada",
]

IGNORE_FERRY_STOP_NAMES = [
    "aliaport", "ulusoy", "seferihisar (sığacık)", "izmir",
]

IZBAN_KEYWORDS = ["izban", "i̇zban", "banliyö"]


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def normalize_name(name: str) -> str:
    if not name:
        return ""
    s = name.strip()
    for suffix in [" (Yön 1)", " (Yön 2)", " Platform 1", " Platform 2", " İskelesi", " İstasyonu", " Durağı"]:
        if s.endswith(suffix):
            s = s[: -len(suffix)].strip()
    return s


def should_ignore_route(tags: dict) -> bool:
    name = (tags.get("name", "") or "").lower()
    desc = (tags.get("description", "") or "").lower()
    operator = (tags.get("operator", "") or "").lower()
    network = (tags.get("network", "") or "").lower()
    combined = f"{name} {desc} {operator} {network}"
    return any(kw in combined for kw in IGNORE_ROUTE_KEYWORDS)


def classify_relation(tags: dict) -> str:
    route = tags.get("route", "")
    name = (tags.get("name", "") or "").lower()
    operator = (tags.get("operator", "") or "").lower()
    network = (tags.get("network", "") or "").lower()
    ref = (tags.get("ref", "") or "").lower()
    combined = f"{ref} {name} {operator} {network}"

    if route == "subway":
        return "metro"
    if route == "tram":
        return "tram"
    if route == "ferry":
        return "ferry"
    if any(k in combined for k in IZBAN_KEYWORDS):
        return "urban_rail"
    if route == "light_rail":
        return "metro" if "metro" in combined else "urban_rail"
    return "ignore"


def clean_line_label(mode: str, tags: dict) -> str:
    ref = (tags.get("ref") or "").strip()
    name = (tags.get("name") or "").strip()
    if ref and name and ref.lower() not in name.lower():
        return f"{ref}: {name}"
    return name or ref or mode


def main():
    with open(os.path.join(DATA_DIR, "osm_transit_raw.json"), "r", encoding="utf-8") as f:
        raw = json.load(f)

    stop_tags_by_id = {}
    stop_tags_path = os.path.join(DATA_DIR, "osm_stop_tags.json")
    if os.path.exists(stop_tags_path):
        with open(stop_tags_path, "r", encoding="utf-8") as f:
            st_raw = json.load(f)
        for el in st_raw.get("elements", []):
            stop_tags_by_id[el["id"]] = el.get("tags", {})

    elements = raw.get("elements", [])

    # Also index standalone nodes' tags
    for el in elements:
        if el["type"] == "node" and el.get("tags"):
            stop_tags_by_id[el["id"]] = el["tags"]

    line_features = []
    raw_stops = []

    for el in elements:
        tags = el.get("tags", {})
        if el["type"] != "relation":
            continue
        if should_ignore_route(tags):
            print(f"SKIP route: {tags.get('name', '')} ({tags.get('operator', '')})")
            continue
        mode = classify_relation(tags)
        if mode == "ignore":
            print(f"IGNORE route: {tags.get('name', '')} [route={tags.get('route', '')}]")
            continue

        ref = (tags.get("ref") or "").strip()
        line_name = clean_line_label(mode, tags)
        colour = tags.get("colour") or tags.get("color") or ""

        segments = []
        for member in el.get("members", []):
            mtype = member.get("type")
            role = member.get("role", "")
            if mtype == "way" and "geometry" in member:
                coords = [[pt["lon"], pt["lat"]] for pt in member["geometry"]]
                if len(coords) >= 2:
                    segments.append(coords)
            elif mtype == "node" and "lat" in member and "lon" in member:
                if role in ("stop", "stop_entry_only", "stop_exit_only", "platform", ""):
                    nid = member.get("ref")
                    nt = stop_tags_by_id.get(nid, {})
                    nname = normalize_name(nt.get("name") or nt.get("name:tr") or "")
                    # Skip cargo/freight/non-IZDENIZ ferry piers
                    if mode == "ferry" and nname.lower() in IGNORE_FERRY_STOP_NAMES:
                        continue
                    raw_stops.append({
                        "mode": mode,
                        "name": nname,
                        "stop_node_id": nid,
                        "lat": member["lat"],
                        "lon": member["lon"],
                        "line": line_name,
                        "ref": ref,
                        "source": "relation_member",
                    })

        if segments:
            line_features.append({
                "type": "Feature",
                "properties": {
                    "osm_id": el["id"],
                    "mode": mode,
                    "name": line_name,
                    "ref": ref,
                    "operator": tags.get("operator", ""),
                    "network": tags.get("network", ""),
                    "colour": colour,
                },
                "geometry": {
                    "type": "MultiLineString",
                    "coordinates": segments,
                },
            })

    # Add standalone tram stops only if they are missing from relations (avoid proposed metro/cargo ferry!)
    # Check ferry terminal standalone nodes ONLY if within 200 m of an operating ferry route geometry
    ferry_route_pts = []
    for lf in line_features:
        if lf["properties"]["mode"] == "ferry":
            for seg in lf["geometry"]["coordinates"]:
                # Endpoints of ferry routes are always piers
                ferry_route_pts.append(seg[0])
                ferry_route_pts.append(seg[-1])

    for el in elements:
        if el["type"] != "node":
            continue
        tags = el.get("tags", {})
        name = normalize_name(tags.get("name") or tags.get("name:tr") or "")
        lat, lon = el["lat"], el["lon"]
        if tags.get("amenity") == "ferry_terminal":
            if name.lower() in IGNORE_FERRY_STOP_NAMES:
                continue
            # Keep if within 300 m of any operating ferry route endpoint
            near_route = any(haversine_m(lat, lon, rpt[1], rpt[0]) <= 350 for rpt in ferry_route_pts)
            if near_route:
                raw_stops.append({
                    "mode": "ferry",
                    "name": name,
                    "stop_node_id": el["id"],
                    "lat": lat,
                    "lon": lon,
                    "line": "",
                    "ref": "",
                    "source": "standalone_node",
                })

    # Deduplicate stops per mode
    by_mode = defaultdict(list)
    for st in raw_stops:
        by_mode[st["mode"]].append(st)

    station_features = []
    for mode, items in sorted(by_mode.items()):
        radius = DEDUP_RADIUS_M.get(mode, 150)
        items.sort(key=lambda x: (0 if x["name"] else 1, 0 if x["source"] == "relation_member" else 1))
        clusters = []
        for st in items:
            matched = None
            for cl in clusters:
                clat = sum(cl["lats"]) / len(cl["lats"])
                clon = sum(cl["lons"]) / len(cl["lons"])
                if haversine_m(st["lat"], st["lon"], clat, clon) <= radius:
                    matched = cl
                    break
            if matched is not None:
                matched["lats"].append(st["lat"])
                matched["lons"].append(st["lon"])
                if st["name"]:
                    matched["names"].append(st["name"])
                if st["line"]:
                    matched["lines"].add(st["line"])
            else:
                clusters.append({
                    "mode": mode,
                    "lats": [st["lat"]],
                    "lons": [st["lon"]],
                    "names": [st["name"]] if st["name"] else [],
                    "lines": {st["line"]} if st["line"] else set(),
                })

        for cl in clusters:
            lat = sum(cl["lats"]) / len(cl["lats"])
            lon = sum(cl["lons"]) / len(cl["lons"])
            name = max(set(cl["names"]), key=cl["names"].count) if cl["names"] else f"{mode.replace('_', ' ').title()} Stop"
            station_features.append({
                "type": "Feature",
                "properties": {
                    "mode": mode,
                    "name": name,
                    "lines": sorted(cl["lines"]),
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [round(lon, 6), round(lat, 6)],
                },
            })

    with open(os.path.join(DATA_DIR, "lines.geojson"), "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": line_features}, f, ensure_ascii=False)
    with open(os.path.join(DATA_DIR, "stations.geojson"), "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": station_features}, f, ensure_ascii=False)

    print("\nSaved lines.geojson:", Counter(ft["properties"]["mode"] for ft in line_features))
    print("Saved stations.geojson:", Counter(ft["properties"]["mode"] for ft in station_features))
    for mode in ("metro", "urban_rail", "tram", "ferry"):
        names = sorted(set(ft["properties"]["name"] for ft in station_features if ft["properties"]["mode"] == mode))
        print(f"\n[{mode}] ({sum(1 for ft in station_features if ft['properties']['mode'] == mode)} stops, {len(names)} unique names):")
        print("  " + ", ".join(names))


if __name__ == "__main__":
    main()
