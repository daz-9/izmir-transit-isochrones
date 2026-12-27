"""Render high-resolution PNG sets (with & without station nodes) for Izmir transit isochrones."""

import io
import json
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
from matplotlib.collections import LineCollection
from matplotlib.patches import PathPatch
from matplotlib.path import Path
import numpy as np
from PIL import Image
import requests

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT_DIR, "data")
TILE_CACHE = os.path.join(DATA_DIR, "tiles_cache")
OUT_DIR = os.path.join(ROOT_DIR, "renders")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
}

ESRI_BASE = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}"
ESRI_REF = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}"

MODE_STYLE = {
    "metro":      {"label": "Metro (M1)",         "color": "#ef4444", "lw": 2.4, "ls": "-",  "ms": 58, "z": 16},
    "urban_rail": {"label": "İZBAN (Urban Rail)", "color": "#3b82f6", "lw": 2.2, "ls": "-",  "ms": 52, "z": 15},
    "tram":       {"label": "Tram (T1/T2/T3)",    "color": "#22c55e", "lw": 1.9, "ls": "-",  "ms": 30, "z": 14},
    "ferry":      {"label": "Ferry (İZDENİZ)",    "color": "#eab308", "lw": 1.8, "ls": "--", "ms": 62, "z": 17},
}

# (filename_slug, title, subtitle, (lon_min, lat_min, lon_max, lat_max), tile_zoom, label_stations)
VIEWS = [
    ("01_full_corridor", "İzmir Transit Isochrones — Full Corridor", "Aliağa to Selçuk · Metro, İZBAN, Tram & Ferry", (26.60, 37.92, 27.48, 38.82), 10, False),
    ("02_core_bay",      "İzmir Transit Isochrones — Core Gulf",     "Narlıdere · Konak · Karşıyaka · Bornova · Çiğli", (26.96, 38.35, 27.27, 38.52), 12, False),
    ("03_konak_alsancak","Konak & Alsancak",                         "Historic core · M1 Metro, T2 Tram, İZBAN & Ferry hub", (27.105, 38.405, 27.185, 38.452), 14, True),
    ("04_karsiyaka_bostanli", "Karşıyaka & Bostanlı",                "North shore · T1 Tram, İZBAN & Ferry piers", (27.065, 38.442, 27.145, 38.485), 14, True),
    ("05_bornova_bayrakli", "Bornova & Bayraklı",                    "Ege University · Evka 3 · Halkapınar · İZBAN", (27.145, 38.425, 27.245, 38.482), 14, True),
    ("06_balcova_goztepe", "Balçova, Göztepe & Üçkuyular",           "South shore · M1 Narlıdere extension, T2 Tram & Ferry", (27.000, 38.380, 27.115, 38.425), 14, True),
    ("07_cigli_mavisehir", "Çiğli & Mavişehir",                      "T1 / T3 Trams · İZBAN · Katip Çelebi University", (27.015, 38.455, 27.110, 38.522), 14, True),
    ("08_gaziemir_airport", "Şirinyer, Gaziemir & Airport",          "Southern İZBAN urban corridor · ESBAŞ & ADB Airport", (27.115, 38.285, 27.215, 38.405), 13, True),
    ("09_all_konak",     "All of Konak District",                    "Göztepe · Hatay · Üçyol · Konak · Alsancak · Halkapınar · Yenişehir", (27.060, 38.380, 27.190, 38.455), 14, True),
]

R_MERC = 6378137.0


def lonlat_to_merc(lon, lat):
    x = R_MERC * math.radians(lon)
    lat_c = max(-85.05112878, min(85.05112878, lat))
    y = R_MERC * math.log(math.tan(math.pi / 4.0 + math.radians(lat_c) / 2.0))
    return x, y


def lonlat_arr_to_merc(coords):
    arr = np.asarray(coords, dtype=np.float64)
    lon = arr[:, 0]
    lat = np.clip(arr[:, 1], -85.05112878, 85.05112878)
    x = R_MERC * np.radians(lon)
    y = R_MERC * np.log(np.tan(np.pi / 4.0 + np.radians(lat) / 2.0))
    return np.column_stack((x, y))


def lonlat_to_tile(lon, lat, z):
    n = 2 ** z
    xt = int((lon + 180.0) / 360.0 * n)
    lat_r = math.radians(lat)
    yt = int((1.0 - math.log(math.tan(lat_r) + 1.0 / math.cos(lat_r)) / math.pi) / 2.0 * n)
    return xt, yt


def tile_to_lonlat(xt, yt, z):
    n = 2 ** z
    lon = xt / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * yt / n))))
    return lon, lat


def fetch_single_tile(layer_name, url_tmpl, z, x, y):
    os.makedirs(TILE_CACHE, exist_ok=True)
    fp = os.path.join(TILE_CACHE, f"{layer_name}_{z}_{x}_{y}.png")
    if os.path.exists(fp) and os.path.getsize(fp) > 100:
        return (x, y), Image.open(fp).convert("RGBA")
    url = url_tmpl.format(z=z, x=x, y=y)
    for _ in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=12)
            if r.status_code == 200 and r.content:
                img = Image.open(io.BytesIO(r.content)).convert("RGBA")
                img.save(fp)
                return (x, y), img
        except Exception:
            time.sleep(0.5)
    return (x, y), Image.new("RGBA", (256, 256), (18, 24, 38, 255))


def fetch_basemap_mosaic(bbox, z):
    lon_min, lat_min, lon_max, lat_max = bbox
    x0, y1 = lonlat_to_tile(lon_min, lat_min, z)
    x1, y0 = lonlat_to_tile(lon_max, lat_max, z)
    xs = list(range(x0, x1 + 1))
    ys = list(range(y0, y1 + 1))

    w_px = len(xs) * 256
    h_px = len(ys) * 256
    canvas = Image.new("RGBA", (w_px, h_px), (15, 23, 42, 255))

    def _get_pair(xy):
        tx, ty = xy
        _, base = fetch_single_tile("esri_base", ESRI_BASE, z, tx, ty)
        _, ref = fetch_single_tile("esri_ref", ESRI_REF, z, tx, ty)
        base.alpha_composite(ref)
        return (tx, ty), base

    pairs = [(tx, ty) for ty in ys for tx in xs]
    with ThreadPoolExecutor(max_workers=8) as ex:
        for (tx, ty), img in ex.map(_get_pair, pairs):
            canvas.paste(img, ((tx - x0) * 256, (ty - y0) * 256))

    # Mercator extent of stitched mosaic
    tl_lon, tl_lat = tile_to_lonlat(x0, y0, z)
    br_lon, br_lat = tile_to_lonlat(x1 + 1, y1 + 1, z)
    xmin, ymax = lonlat_to_merc(tl_lon, tl_lat)
    xmax, ymin = lonlat_to_merc(br_lon, br_lat)
    return np.asarray(canvas), (xmin, xmax, ymin, ymax)


def geom_to_patches(geom):
    """Convert GeoJSON Polygon/MultiPolygon (WGS84) to list of matplotlib PathPatch (EPSG:3857) preserving holes."""
    patches = []
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    for poly in polys:
        verts = []
        codes = []
        for ring in poly:
            if len(ring) < 3:
                continue
            pts = lonlat_arr_to_merc(ring)
            verts.extend(pts)
            codes.append(Path.MOVETO)
            codes.extend([Path.LINETO] * (len(pts) - 2))
            codes.append(Path.CLOSEPOLY)
        if verts:
            patches.append(PathPatch(Path(verts, codes)))
    return patches


def add_scale_bar(ax, xmin, xmax, ymin, ymax, lat_mid):
    """Draw a clean metric scale bar in the lower-right corner."""
    width_m = (xmax - xmin) * math.cos(math.radians(lat_mid))
    # Pick nice round bar length (~15-22% of map width)
    target = width_m * 0.18
    choices = [250, 500, 1000, 2000, 5000, 10000, 20000]
    bar_real_m = min(choices, key=lambda c: abs(c - target))
    bar_merc = bar_real_m / math.cos(math.radians(lat_mid))

    dx = xmax - xmin
    dy = ymax - ymin
    x_end = xmax - dx * 0.03
    x_start = x_end - bar_merc
    y_pos = ymin + dy * 0.055

    # Backdrop pill
    bg = mpatches.FancyBboxPatch(
        (x_start - dx * 0.015, y_pos - dy * 0.025),
        bar_merc + dx * 0.03, dy * 0.068,
        boxstyle="round,pad=0,rounding_size=" + str(dy * 0.01),
        facecolor=(0.06, 0.09, 0.16, 0.82),
        edgecolor=(0.58, 0.64, 0.72, 0.35),
        linewidth=0.8,
        zorder=25,
    )
    ax.add_patch(bg)
    ax.plot([x_start, x_end], [y_pos, y_pos], color="#f8fafc", linewidth=2.8, solid_capstyle="butt", zorder=26)
    ax.plot([x_start, x_start], [y_pos - dy * 0.008, y_pos + dy * 0.008], color="#f8fafc", linewidth=1.6, zorder=26)
    ax.plot([x_end, x_end], [y_pos - dy * 0.008, y_pos + dy * 0.008], color="#f8fafc", linewidth=1.6, zorder=26)
    label = f"{bar_real_m / 1000:.0f} km" if bar_real_m >= 1000 else f"{bar_real_m} m"
    ax.text((x_start + x_end) / 2, y_pos + dy * 0.014, label, color="#f8fafc",
            fontsize=8.5, fontweight="bold", ha="center", va="bottom", zorder=26)


def render_view(slug, title, subtitle, bbox, zoom, label_stations, iso5_all, iso15_all, lines, stations, mosaic, mosaic_ext, show_nodes, out_path):
    lon_min, lat_min, lon_max, lat_max = bbox
    xmin, ymin = lonlat_to_merc(lon_min, lat_min)
    xmax, ymax = lonlat_to_merc(lon_max, lat_max)
    lat_mid = (lat_min + lat_max) / 2.0

    # Compute exact aspect ratio so the frame matches 16:10 cleanly
    target_aspect = 16.0 / 10.0
    dx = xmax - xmin
    dy = ymax - ymin
    cur_aspect = dx / dy
    if cur_aspect > target_aspect:
        new_dy = dx / target_aspect
        cy = (ymin + ymax) / 2.0
        ymin, ymax = cy - new_dy / 2.0, cy + new_dy / 2.0
    else:
        new_dx = dy * target_aspect
        cx = (xmin + xmax) / 2.0
        xmin, xmax = cx - new_dx / 2.0, cx + new_dx / 2.0

    fig = plt.figure(figsize=(16, 10), dpi=150, facecolor="#0f172a")
    ax = fig.add_axes([0, 0, 1, 1], facecolor="#0f172a")
    ax.imshow(mosaic, extent=mosaic_ext, aspect="auto", zorder=1, interpolation="bilinear")

    # 15-minute isochrone (outer sky-blue walkshed)
    for p in geom_to_patches(iso15_all["geometry"]):
        p.set_facecolor((0.22, 0.74, 0.97, 0.28))
        p.set_edgecolor((0.49, 0.83, 0.99, 0.85))
        p.set_linewidth(0.85)
        p.set_zorder(5)
        ax.add_patch(p)

    # 5-minute isochrone (inner amber/orange walkshed)
    for p in geom_to_patches(iso5_all["geometry"]):
        p.set_facecolor((0.98, 0.45, 0.09, 0.50))
        p.set_edgecolor((0.99, 0.73, 0.45, 0.92))
        p.set_linewidth(0.95)
        p.set_zorder(6)
        ax.add_patch(p)

    # Transit routes
    for mode in ("ferry", "tram", "urban_rail", "metro"):
        st = MODE_STYLE[mode]
        segs = []
        for lf in lines:
            if lf["properties"]["mode"] != mode:
                continue
            for seg in lf["geometry"]["coordinates"]:
                if len(seg) >= 2:
                    segs.append(lonlat_arr_to_merc(seg))
        if segs:
            lc = LineCollection(
                segs,
                colors=st["color"],
                linewidths=st["lw"] if zoom >= 13 else st["lw"] * 0.82,
                linestyles=st["ls"],
                alpha=0.88 if mode != "ferry" else 0.78,
                zorder=8 + (1 if mode == "metro" else 0),
            )
            ax.add_collection(lc)

    # Station nodes & optional close-up labels
    if show_nodes:
        seen_labels = set()
        for mode in ("tram", "urban_rail", "metro", "ferry"):
            st = MODE_STYLE[mode]
            xs, ys = [], []
            for sf in stations:
                if sf["properties"]["mode"] != mode:
                    continue
                lon, lat = sf["geometry"]["coordinates"]
                mx, my = lonlat_to_merc(lon, lat)
                if xmin <= mx <= xmax and ymin <= my <= ymax:
                    xs.append(mx)
                    ys.append(my)
                    if label_stations:
                        name = sf["properties"]["name"]
                        # Avoid double-labeling transfer stations with identical/close names
                        key = (name, int(mx // 220), int(my // 220))
                        if key not in seen_labels and not any(abs(mx - lx) < 220 and abs(my - ly) < 160 for (_, lx, ly) in seen_labels if isinstance(_, str) and _ == name):
                            # Check spatial proximity to already drawn label
                            if not any(abs(mx - lx) < 260 and abs(my - ly) < 130 for (_, lx, ly) in seen_labels):
                                seen_labels.add((name, mx, my))
                                fs = 6.7 if mode == "tram" else 7.6
                                fw = "normal" if mode == "tram" else "bold"
                                ax.text(
                                    mx, my + (ymax - ymin) * 0.011, name,
                                    color="#f8fafc", fontsize=fs, fontweight=fw,
                                    ha="center", va="bottom", zorder=19,
                                    path_effects=[pe.withStroke(linewidth=2.4, foreground="#0f172a")],
                                )
            if xs:
                scale = 0.75 if zoom <= 11 else (0.95 if zoom == 12 else 1.25)
                ax.scatter(
                    xs, ys,
                    s=st["ms"] * scale,
                    c=st["color"],
                    edgecolors="#ffffff",
                    linewidths=1.1 if zoom >= 12 else 0.7,
                    zorder=st["z"],
                )

    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.axis("off")

    # Title card (top-left)
    mode_tag = "Stations ON" if show_nodes else "Stations OFF"
    title_text = f"{title}"
    sub_text = f"{subtitle}  ·  {mode_tag}"
    t_box = ax.text(
        0.02, 0.965, f"{title_text}\n",
        transform=ax.transAxes, color="#f8fafc", fontsize=15.5, fontweight="bold",
        va="top", ha="left", zorder=30,
        bbox=dict(boxstyle="round,pad=0.55", facecolor=(0.06, 0.09, 0.16, 0.88),
                  edgecolor=(0.58, 0.64, 0.72, 0.35), linewidth=1.0),
    )
    # Render subtitle cleanly right below inside the same region by drawing combined box
    t_box.remove()
    ax.text(
        0.02, 0.965, title_text,
        transform=ax.transAxes, color="#f8fafc", fontsize=14.5, fontweight="bold",
        va="top", ha="left", zorder=31,
        bbox=dict(boxstyle="round,pad=0.45", facecolor=(0.06, 0.09, 0.16, 0.88),
                  edgecolor=(0.58, 0.64, 0.72, 0.35), linewidth=1.0),
    )
    ax.text(
        0.02, 0.908, sub_text,
        transform=ax.transAxes, color="#cbd5e1", fontsize=9.2,
        va="top", ha="left", zorder=31,
        bbox=dict(boxstyle="round,pad=0.3", facecolor=(0.06, 0.09, 0.16, 0.78),
                  edgecolor="none"),
    )

    # Legend (bottom-left)
    handles = [
        mpatches.Patch(facecolor=(0.98, 0.45, 0.09, 0.62), edgecolor="#fdba74", linewidth=1.1, label="5-min walk (400 m · 23.4 km²)"),
        mpatches.Patch(facecolor=(0.22, 0.74, 0.97, 0.38), edgecolor="#7dd3fc", linewidth=1.1, label="15-min walk (1,200 m · 104.4 km²)"),
        Line2D([0], [0], color=MODE_STYLE["metro"]["color"], lw=2.6, label="Metro (M1 · 24 stops)"),
        Line2D([0], [0], color=MODE_STYLE["urban_rail"]["color"], lw=2.4, label="İZBAN (41 stops)"),
        Line2D([0], [0], color=MODE_STYLE["tram"]["color"], lw=2.1, label="Tram (T1/T2/T3 · 50 stops)"),
        Line2D([0], [0], color=MODE_STYLE["ferry"]["color"], lw=2.0, ls="--", label="Ferry (İZDENİZ · 11 piers)"),
    ]
    leg = ax.legend(
        handles=handles, loc="lower left", bbox_to_anchor=(0.018, 0.025),
        frameon=True, facecolor=(0.06, 0.09, 0.16, 0.88), edgecolor=(0.58, 0.64, 0.72, 0.35),
        labelcolor="#f1f5f9", fontsize=8.8, borderpad=0.65, handlelength=2.2,
        title="Walking Speed: 4.8 km/h (80 m/min)", title_fontsize=8.2,
    )
    leg.get_title().set_color("#94a3b8")
    leg.set_zorder(30)

    # Scale bar & attribution
    add_scale_bar(ax, xmin, xmax, ymin, ymax, lat_mid)
    ax.text(
        0.985, 0.015, "Data © OpenStreetMap contributors · Basemap © Esri · Projected EPSG:3857 / Isochrones EPSG:32635",
        transform=ax.transAxes, color="#94a3b8", fontsize=7.0, ha="right", va="bottom", zorder=30,
        bbox=dict(boxstyle="round,pad=0.22", facecolor=(0.06, 0.09, 0.16, 0.68), edgecolor="none"),
    )

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    fig.savefig(out_path, dpi=150, facecolor="#0f172a")
    plt.close(fig)


def expand_bbox_to_aspect(bbox, target_aspect=16.0 / 10.0):
    lon_min, lat_min, lon_max, lat_max = bbox
    xmin, ymin = lonlat_to_merc(lon_min, lat_min)
    xmax, ymax = lonlat_to_merc(lon_max, lat_max)
    dx, dy = xmax - xmin, ymax - ymin
    if dx / dy > target_aspect:
        new_dy = dx / target_aspect
        cy = (ymin + ymax) / 2.0
        ymin, ymax = cy - new_dy / 2.0, cy + new_dy / 2.0
    else:
        new_dx = dy * target_aspect
        cx = (xmin + xmax) / 2.0
        xmin, xmax = cx - new_dx / 2.0, cx + new_dx / 2.0
    # Convert back to WGS84 for tile fetching
    def merc_to_lonlat(x, y):
        lon = math.degrees(x / R_MERC)
        lat = math.degrees(2.0 * math.atan(math.exp(y / R_MERC)) - math.pi / 2.0)
        return lon, lat
    lo0, la0 = merc_to_lonlat(xmin, ymin)
    lo1, la1 = merc_to_lonlat(xmax, ymax)
    return (lo0, la0, lo1, la1), (xmin, xmax, ymin, ymax)


def main():
    with open(os.path.join(DATA_DIR, "isochrones_5min.geojson"), "r", encoding="utf-8") as f:
        iso5_all = next(ft for ft in json.load(f)["features"] if ft["properties"]["mode"] == "all")
    with open(os.path.join(DATA_DIR, "isochrones_15min.geojson"), "r", encoding="utf-8") as f:
        iso15_all = next(ft for ft in json.load(f)["features"] if ft["properties"]["mode"] == "all")
    with open(os.path.join(DATA_DIR, "lines.geojson"), "r", encoding="utf-8") as f:
        lines = json.load(f)["features"]
    with open(os.path.join(DATA_DIR, "stations.geojson"), "r", encoding="utf-8") as f:
        stations = json.load(f)["features"]

    for slug, title, subtitle, bbox, zoom, label_stations in VIEWS:
        t0 = time.time()
        print(f"Fetching basemap for {slug} (z={zoom})...")
        full_bbox, _ = expand_bbox_to_aspect(bbox)
        mosaic, mosaic_ext = fetch_basemap_mosaic(full_bbox, zoom)

        for show_nodes, folder in [(True, "with_nodes"), (False, "without_nodes")]:
            out_path = os.path.join(OUT_DIR, folder, f"{slug}.png")
            render_view(
                slug, title, subtitle, full_bbox, zoom, label_stations,
                iso5_all, iso15_all, lines, stations, mosaic, mosaic_ext,
                show_nodes, out_path,
            )
        print(f"  Rendered {slug} (with & without nodes) in {time.time() - t0:.1f}s")

    print(f"\nAll renders complete in {OUT_DIR}")


if __name__ == "__main__":
    main()
