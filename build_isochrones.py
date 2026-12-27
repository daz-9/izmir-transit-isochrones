"""Compute true street-network walking isochrones (5 min & 15 min) for Izmir transit."""

import json
import math
import os
import time
from collections import defaultdict

import networkx as nx
import numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree
import shapely
from shapely.geometry import LineString, mapping
from shapely.ops import linemerge, unary_union

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
STREETS_DIR = os.path.join(DATA_DIR, "streets")

# Standard urban planning walking speed: 4.8 km/h = 80 m/min
WALK_SPEED_KMH = 4.8
WALK_SPEED_M_MIN = WALK_SPEED_KMH * 1000.0 / 60.0  # 80.0 m/min

CUTOFFS = {
    5: 5 * WALK_SPEED_M_MIN,    # 400 m
    15: 15 * WALK_SPEED_M_MIN,  # 1200 m
}

# Edge buffer radius (m) to turn reachable street network into walkable walkshed polygons
BUFFER_RADIUS_M = {
    5: 38.0,
    15: 45.0,
}

# Modes to compute
MODES = ["metro", "urban_rail", "tram", "ferry"]

# UTM Zone 35N (meters, ideal for Izmir ~27E)
TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32635", always_xy=True)
TO_WGS84 = Transformer.from_crs("EPSG:32635", "EPSG:4326", always_xy=True)


def load_street_graph():
    manifest_path = os.path.join(STREETS_DIR, "manifest.json")
    with open(manifest_path, "r", encoding="utf-8") as f:
        files = json.load(f)

    t0 = time.time()
    node_coords_wgs = {}
    edges = []

    for fp in files:
        if not os.path.exists(fp):
            continue
        with open(fp, "r", encoding="utf-8") as f:
            data = json.load(f)
        for el in data.get("elements", []):
            etype = el["type"]
            if etype == "node":
                node_coords_wgs[el["id"]] = (el["lon"], el["lat"])
            elif etype == "way":
                nds = el.get("nodes", [])
                if len(nds) >= 2:
                    for i in range(len(nds) - 1):
                        edges.append((nds[i], nds[i + 1]))

    print(f"Loaded raw OSM: {len(node_coords_wgs):,} nodes, {len(edges):,} edge refs in {time.time() - t0:.1f}s")

    # Filter to nodes actually referenced by edges
    used_nodes = set()
    for u, v in edges:
        if u in node_coords_wgs and v in node_coords_wgs:
            used_nodes.add(u)
            used_nodes.add(v)

    node_ids = list(used_nodes)
    lons = np.array([node_coords_wgs[n][0] for n in node_ids], dtype=np.float64)
    lats = np.array([node_coords_wgs[n][1] for n in node_ids], dtype=np.float64)
    xs, ys = TO_UTM.transform(lons, lats)
    node_xy = {nid: (float(xs[i]), float(ys[i])) for i, nid in enumerate(node_ids)}

    G = nx.Graph()
    for nid, (x, y) in node_xy.items():
        G.add_node(nid, x=x, y=y)

    for u, v in edges:
        if u in node_xy and v in node_xy and u != v:
            x1, y1 = node_xy[u]
            x2, y2 = node_xy[v]
            dist = math.hypot(x2 - x1, y2 - y1)
            # Ignore absurdly long glitches (> 2 km single edge)
            if 0.0 < dist < 2000.0:
                if not G.has_edge(u, v) or dist < G[u][v]["weight"]:
                    G.add_edge(u, v, weight=dist)

    print(f"Graph built: {G.number_of_nodes():,} nodes, {G.number_of_edges():,} edges in {time.time() - t0:.1f}s")

    # Identify component sizes so stations snap to a real walkable street component
    comp_size = {}
    for comp in nx.connected_components(G):
        sz = len(comp)
        for n in comp:
            comp_size[n] = sz

    return G, node_ids, xs, ys, node_xy, comp_size


def snap_stations(stations, node_ids, xs, ys, comp_size, max_dist=300.0):
    """Snap each station to the nearest street node in a connected component of >= 20 nodes."""
    coords = np.column_stack((xs, ys))
    tree = cKDTree(coords)

    snapped = []
    skipped = 0
    for ft in stations:
        lon, lat = ft["geometry"]["coordinates"]
        sx, sy = TO_UTM.transform(lon, lat)
        dists, idxs = tree.query([sx, sy], k=min(25, len(node_ids)))
        if np.isscalar(dists):
            dists, idxs = [dists], [idxs]
        chosen = None
        chosen_dist = None
        # Prefer a node in a real street component (>= 20 nodes) within max_dist
        for d, idx in zip(dists, idxs):
            if d > max_dist:
                break
            nid = node_ids[idx]
            if comp_size.get(nid, 0) >= 20:
                chosen = nid
                chosen_dist = float(d)
                break
        # Fallback: nearest node within max_dist
        if chosen is None and len(dists) > 0 and dists[0] <= max_dist:
            chosen = node_ids[idxs[0]]
            chosen_dist = float(dists[0])
        if chosen is None:
            skipped += 1
            print(f"  WARN: Station too far from street network: {ft['properties']['name']} ({ft['properties']['mode']})")
            continue
        snapped.append({
            "mode": ft["properties"]["mode"],
            "name": ft["properties"]["name"],
            "node": chosen,
            "snap_dist": chosen_dist,
            "xy": (sx, sy),
        })
    print(f"Snapped {len(snapped)}/{len(stations)} stations (skipped {skipped}).")
    return snapped


def geom_to_wgs84(geom):
    """Convert a Shapely geometry from UTM 35N to WGS84 GeoJSON dict."""
    geom_dict = mapping(geom)

    def _transform_ring(ring):
        arr = np.array(ring, dtype=np.float64)
        lons, lats = TO_WGS84.transform(arr[:, 0], arr[:, 1])
        return [[round(float(lo), 6), round(float(la), 6)] for lo, la in zip(lons, lats)]

    gtype = geom_dict["type"]
    if gtype == "Polygon":
        return {
            "type": "Polygon",
            "coordinates": [_transform_ring(r) for r in geom_dict["coordinates"]],
        }
    if gtype == "MultiPolygon":
        return {
            "type": "MultiPolygon",
            "coordinates": [[_transform_ring(r) for r in poly] for poly in geom_dict["coordinates"]],
        }
    return geom_dict


def fast_buffer_union(segments, buffer_m):
    """Fast vectorized Shapely 2.0 buffer + grid-snapped hierarchical union."""
    if not segments:
        return None
    # Group segments into 1 km spatial tiles so each union is tiny and cache-friendly
    tiles = defaultdict(list)
    tile_size = 1000.0
    for seg in segments:
        (x1, y1), (x2, y2) = seg
        tx = int(((x1 + x2) * 0.5) // tile_size)
        ty = int(((y1 + y2) * 0.5) // tile_size)
        tiles[(tx, ty)].append(LineString(seg))

    tile_polys = []
    for lines in tiles.values():
        merged = linemerge(lines)
        if merged.is_empty:
            continue
        poly = shapely.buffer(merged, buffer_m, quad_segs=2)
        if not poly.is_empty:
            tile_polys.append(poly)

    if not tile_polys:
        return None
    unioned = shapely.union_all(tile_polys, grid_size=2.0)
    smoothed = (
        shapely.buffer(shapely.buffer(unioned, 16.0, quad_segs=2), -16.0, quad_segs=2)
        .simplify(10.0, preserve_topology=True)
    )
    return smoothed


def build_isochrone_polygon(G, node_xy, source_nodes, cutoff_m, buffer_m):
    """Run multi-source Dijkstra and turn reachable edges (with partial interpolation) into a UTM polygon."""
    if not source_nodes:
        return None, 0.0

    lengths = nx.multi_source_dijkstra_path_length(
        G, source_nodes, cutoff=cutoff_m, weight="weight"
    )
    if not lengths:
        return None, 0.0

    segments = []
    seen_edges = set()
    for u, du in lengths.items():
        x1, y1 = node_xy[u]
        for v, data in G[u].items():
            key = (u, v) if u < v else (v, u)
            if key in seen_edges:
                continue
            seen_edges.add(key)
            x2, y2 = node_xy[v]
            w = data["weight"]
            dv = lengths.get(v)
            if dv is not None and dv <= cutoff_m:
                segments.append([(x1, y1), (x2, y2)])
            else:
                rem = cutoff_m - du
                if rem > 0 and w > 0:
                    t = min(1.0, rem / w)
                    xm = x1 + t * (x2 - x1)
                    ym = y1 + t * (y2 - y1)
                    segments.append([(x1, y1), (xm, ym)])

    if not segments:
        return None, 0.0

    poly = fast_buffer_union(segments, buffer_m)
    if poly is None or poly.is_empty:
        return None, 0.0
    return poly, round(poly.area / 1e6, 2)


def main():
    stations_path = os.path.join(DATA_DIR, "stations.geojson")
    with open(stations_path, "r", encoding="utf-8") as f:
        stations = json.load(f)["features"]

    G, node_ids, xs, ys, node_xy, comp_size = load_street_graph()
    snapped = snap_stations(stations, node_ids, xs, ys, comp_size)

    by_mode_nodes = defaultdict(set)
    all_nodes = set()
    for s in snapped:
        if s["mode"] in MODES:
            by_mode_nodes[s["mode"]].add(s["node"])
            all_nodes.add(s["node"])

    stats = {
        "walk_speed_kmh": WALK_SPEED_KMH,
        "walk_speed_m_min": WALK_SPEED_M_MIN,
        "cutoffs_m": CUTOFFS,
        "station_counts": {m: sum(1 for s in stations if s["properties"]["mode"] == m) for m in MODES},
        "total_stations": len(stations),
        "area_km2": {},
    }

    for minutes, cutoff_m in CUTOFFS.items():
        buf_m = BUFFER_RADIUS_M[minutes]
        features = []
        mode_polys = []
        stats["area_km2"][str(minutes)] = {}
        print(f"\n=== Computing {minutes}-minute isochrones ({cutoff_m:.0f} m, buffer {buf_m:.0f} m) ===")

        # 1. Per mode (fast tiled buffer + union)
        for mode in MODES:
            t0 = time.time()
            nodes = by_mode_nodes.get(mode, set())
            if not nodes:
                continue
            poly, area = build_isochrone_polygon(G, node_xy, nodes, cutoff_m, buf_m)
            if poly is not None:
                mode_polys.append(poly)
                features.append({
                    "type": "Feature",
                    "properties": {
                        "group": f"{minutes}min",
                        "minutes": minutes,
                        "distance_m": cutoff_m,
                        "mode": mode,
                        "label": f"{mode.replace('_', ' ').title()} — {minutes} min walk ({cutoff_m:.0f} m)",
                        "area_km2": area,
                    },
                    "geometry": geom_to_wgs84(poly),
                })
                stats["area_km2"][str(minutes)][mode] = area
                print(f"  [{mode:10s}] {area:7.2f} km² ({time.time() - t0:.1f}s)")

        # 2. Combined ("all") = union of all 4 mode polygons (mathematically identical & instant!)
        if mode_polys:
            t0 = time.time()
            all_poly = shapely.union_all(mode_polys, grid_size=2.0).simplify(10.0, preserve_topology=True)
            all_area = round(all_poly.area / 1e6, 2)
            features.insert(0, {
                "type": "Feature",
                "properties": {
                    "group": f"{minutes}min",
                    "minutes": minutes,
                    "distance_m": cutoff_m,
                    "mode": "all",
                    "label": f"All Transit — {minutes} min walk ({cutoff_m:.0f} m)",
                    "area_km2": all_area,
                },
                "geometry": geom_to_wgs84(all_poly),
            })
            stats["area_km2"][str(minutes)]["all"] = all_area
            print(f"  [all       ] {all_area:7.2f} km² ({time.time() - t0:.1f}s)")

        out_path = os.path.join(DATA_DIR, f"isochrones_{minutes}min.geojson")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump({"type": "FeatureCollection", "features": features}, f, ensure_ascii=False)
        print(f"  Saved {out_path}")

    stats_path = os.path.join(DATA_DIR, "stats.json")
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {stats_path}")


if __name__ == "__main__":
    main()
