"""Render high-resolution PNGs showing the impact of planned M2 Metro and IKCU IZBAN station."""

import json
import os
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D

import render_maps as rm

PLANNED_VIEWS = [
    ("10_m2_full_buca_fuar", "M2 Metro Impact — Full Corridor", "Üçyol → Şirinyer → Buca → DEÜ Tınaztepe → Çamlıkule → Fuar İzmir", (27.105, 38.338, 27.208, 38.414), 14, True, True, False),
    ("11_m2_buca_center",    "M2 Impact — Buca Center & DEÜ Tınaztepe", "Buca Belediyesi · Çevik Bir · Hasanağa · Tınaztepe · Buca Koop. · Çamlıkule", (27.148, 38.362, 27.208, 38.398), 14, True, True, False),
    ("12_m2_stage2_fuar",    "M2 Impact — Stage 2 (Gediz & Fuar İzmir)", "Çamlıkule · Çamlıpınar · Gediz · Semt Garajı · Fuar İzmir", (27.110, 38.338, 27.175, 38.378), 14, True, True, False),
    ("13_m2_ucyol_sirinyer", "M2 Impact — Üçyol, Zafertepe & Şirinyer", "Linking M1 Metro (Üçyol) directly to İZBAN (Şirinyer)", (27.112, 38.382, 27.168, 38.414), 14, True, True, False),
    ("14_ikcu_izban",        "Planned İKÇÜ İZBAN Station", "Katip Çelebi Üniversitesi campus · T3 Tram & new İZBAN infill station", (27.016, 38.500, 27.060, 38.534), 14, True, False, True),
]


def render_planned_view(slug, title, subtitle, bbox, zoom, label_stations, show_m2, show_ikcu,
                        iso5_all, iso15_all, p_iso5, p_iso15, lines, p_lines, stations, p_stations,
                        mosaic, mosaic_ext, show_nodes, out_path):
    lon_min, lat_min, lon_max, lat_max = bbox
    xmin, ymin = rm.lonlat_to_merc(lon_min, lat_min)
    xmax, ymax = rm.lonlat_to_merc(lon_max, lat_max)
    lat_mid = (lat_min + lat_max) / 2.0

    fig = plt.figure(figsize=(16, 10), dpi=150, facecolor="#0f172a")
    ax = fig.add_axes([0, 0, 1, 1], facecolor="#0f172a")
    ax.imshow(mosaic, extent=mosaic_ext, aspect="auto", zorder=1, interpolation="bilinear")

    # Existing walksheds (drawn behind planned so planned impact pops)
    for p in rm.geom_to_patches(iso15_all["geometry"]):
        p.set_facecolor((0.22, 0.74, 0.97, 0.20))
        p.set_edgecolor((0.49, 0.83, 0.99, 0.65))
        p.set_linewidth(0.7)
        p.set_zorder(4)
        ax.add_patch(p)
    for p in rm.geom_to_patches(iso5_all["geometry"]):
        p.set_facecolor((0.98, 0.45, 0.09, 0.36))
        p.set_edgecolor((0.99, 0.73, 0.45, 0.75))
        p.set_linewidth(0.8)
        p.set_zorder(5)
        ax.add_patch(p)

    # Planned walksheds
    for mode, enabled, rgb in [("planned_m2", show_m2, (0.66, 0.33, 0.97)), ("planned_ikcu", show_ikcu, (0.02, 0.71, 0.83))]:
        if not enabled:
            continue
        f15 = next((ft for ft in p_iso15 if ft["properties"]["mode"] == mode), None)
        f5 = next((ft for ft in p_iso5 if ft["properties"]["mode"] == mode), None)
        if f15:
            for p in rm.geom_to_patches(f15["geometry"]):
                p.set_facecolor((*rgb, 0.26))
                p.set_edgecolor((*rgb, 0.92))
                p.set_linestyle("--")
                p.set_linewidth(1.1)
                p.set_zorder(6)
                ax.add_patch(p)
        if f5:
            for p in rm.geom_to_patches(f5["geometry"]):
                p.set_facecolor((*rgb, 0.50))
                p.set_edgecolor((0.96, 0.96, 1.0, 0.9))
                p.set_linewidth(1.0)
                p.set_zorder(7)
                ax.add_patch(p)

    # Existing transit routes
    for mode in ("ferry", "tram", "urban_rail", "metro"):
        st = rm.MODE_STYLE[mode]
        segs = []
        for lf in lines:
            if lf["properties"]["mode"] != mode:
                continue
            for seg in lf["geometry"]["coordinates"]:
                if len(seg) >= 2:
                    segs.append(rm.lonlat_arr_to_merc(seg))
        if segs:
            ax.add_collection(LineCollection(
                segs, colors=st["color"], linewidths=st["lw"], linestyles=st["ls"], alpha=0.80, zorder=8
            ))

    # Planned M2 tunnel alignment
    if show_m2:
        segs = []
        for lf in p_lines:
            for seg in lf["geometry"]["coordinates"]:
                if len(seg) >= 2:
                    segs.append(rm.lonlat_arr_to_merc(seg))
        if segs:
            ax.add_collection(LineCollection(
                segs, colors="#c084fc", linewidths=3.2, linestyles="--", alpha=0.98, zorder=11
            ))

    # Stations & labels
    if show_nodes:
        seen_labels = []
        # Existing stations
        for mode in ("tram", "urban_rail", "metro", "ferry"):
            st = rm.MODE_STYLE[mode]
            xs, ys = [], []
            for sf in stations:
                if sf["properties"]["mode"] != mode:
                    continue
                lon, lat = sf["geometry"]["coordinates"]
                mx, my = rm.lonlat_to_merc(lon, lat)
                if xmin <= mx <= xmax and ymin <= my <= ymax:
                    xs.append(mx)
                    ys.append(my)
                    if label_stations:
                        name = sf["properties"]["name"]
                        if not any(abs(mx - lx) < 260 and abs(my - ly) < 120 for (lx, ly) in seen_labels):
                            seen_labels.append((mx, my))
                            ax.text(
                                mx, my + (ymax - ymin) * 0.011, name,
                                color="#cbd5e1", fontsize=6.6, ha="center", va="bottom", zorder=18,
                                path_effects=[pe.withStroke(linewidth=2.2, foreground="#0f172a")],
                            )
            if xs:
                ax.scatter(xs, ys, s=st["ms"] * 0.9, c=st["color"], edgecolors="#ffffff", linewidths=1.0, zorder=15)

        # Planned stations (drawn prominently on top)
        for mode, enabled, col in [("planned_m2", show_m2, "#a855f7"), ("planned_ikcu", show_ikcu, "#06b6d4")]:
            if not enabled:
                continue
            xs, ys = [], []
            for sf in p_stations:
                if sf["properties"]["mode"] != mode:
                    continue
                lon, lat = sf["geometry"]["coordinates"]
                mx, my = rm.lonlat_to_merc(lon, lat)
                if xmin <= mx <= xmax and ymin <= my <= ymax:
                    xs.append(mx)
                    ys.append(my)
                    if label_stations:
                        name = sf["properties"]["name"]
                        ax.text(
                            mx, my + (ymax - ymin) * 0.014, name,
                            color="#ffffff", fontsize=7.9, fontweight="bold", ha="center", va="bottom", zorder=22,
                            path_effects=[pe.withStroke(linewidth=2.8, foreground="#0f172a")],
                        )
            if xs:
                ax.scatter(xs, ys, s=95, c=col, edgecolors="#ffffff", linewidths=1.6, zorder=21)

    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.axis("off")

    mode_tag = "Stations ON" if show_nodes else "Stations OFF"
    ax.text(
        0.02, 0.965, title,
        transform=ax.transAxes, color="#f8fafc", fontsize=14.5, fontweight="bold",
        va="top", ha="left", zorder=31,
        bbox=dict(boxstyle="round,pad=0.45", facecolor=(0.06, 0.09, 0.16, 0.88),
                  edgecolor=(0.58, 0.64, 0.72, 0.35), linewidth=1.0),
    )
    ax.text(
        0.02, 0.908, f"{subtitle}  ·  {mode_tag}",
        transform=ax.transAxes, color="#cbd5e1", fontsize=9.2,
        va="top", ha="left", zorder=31,
        bbox=dict(boxstyle="round,pad=0.3", facecolor=(0.06, 0.09, 0.16, 0.78), edgecolor="none"),
    )

    handles = [
        mpatches.Patch(facecolor=(0.98, 0.45, 0.09, 0.48), edgecolor="#fdba74", lw=1.0, label="Existing 5-min walk (23.4 km²)"),
        mpatches.Patch(facecolor=(0.22, 0.74, 0.97, 0.28), edgecolor="#7dd3fc", lw=1.0, label="Existing 15-min walk (104.4 km²)"),
    ]
    if show_m2:
        handles.extend([
            mpatches.Patch(facecolor=(0.66, 0.33, 0.97, 0.50), edgecolor="#f5f3ff", lw=1.0, label="M2 planned 5-min (+3.21 km² net)"),
            mpatches.Patch(facecolor=(0.66, 0.33, 0.97, 0.26), edgecolor="#c084fc", ls="--", lw=1.2, label="M2 planned 15-min (+14.30 km² net)"),
            Line2D([0], [0], color="#c084fc", lw=2.8, ls="--", label="M2 Metro (14 stations)"),
        ])
    if show_ikcu:
        handles.extend([
            mpatches.Patch(facecolor=(0.02, 0.71, 0.83, 0.50), edgecolor="#ecfeff", lw=1.0, label="İKÇÜ planned 5-min (+0.24 km² net)"),
            mpatches.Patch(facecolor=(0.02, 0.71, 0.83, 0.26), edgecolor="#22d3ee", ls="--", lw=1.2, label="İKÇÜ planned 15-min (+1.25 km² net)"),
        ])
    handles.extend([
        Line2D([0], [0], color=rm.MODE_STYLE["metro"]["color"], lw=2.4, label="Metro (M1)"),
        Line2D([0], [0], color=rm.MODE_STYLE["urban_rail"]["color"], lw=2.2, label="İZBAN"),
        Line2D([0], [0], color=rm.MODE_STYLE["tram"]["color"], lw=2.0, label="Tram (T1/T2/T3)"),
    ])
    leg = ax.legend(
        handles=handles, loc="lower left", bbox_to_anchor=(0.018, 0.025),
        frameon=True, facecolor=(0.06, 0.09, 0.16, 0.88), edgecolor=(0.58, 0.64, 0.72, 0.35),
        labelcolor="#f1f5f9", fontsize=8.4, borderpad=0.65, handlelength=2.3,
        title="Walking Speed: 4.8 km/h (80 m/min)", title_fontsize=8.0,
    )
    leg.get_title().set_color("#94a3b8")
    leg.set_zorder(30)

    rm.add_scale_bar(ax, xmin, xmax, ymin, ymax, lat_mid)
    ax.text(
        0.985, 0.015, "Data © OpenStreetMap contributors · Basemap © Esri · Projected EPSG:3857 / Isochrones EPSG:32635",
        transform=ax.transAxes, color="#94a3b8", fontsize=7.0, ha="right", va="bottom", zorder=30,
        bbox=dict(boxstyle="round,pad=0.22", facecolor=(0.06, 0.09, 0.16, 0.68), edgecolor="none"),
    )

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    fig.savefig(out_path, dpi=150, facecolor="#0f172a")
    plt.close(fig)


def main():
    iso5_all = next(ft for ft in json.load(open(os.path.join(rm.DATA_DIR, "isochrones_5min.geojson"), encoding="utf-8"))["features"] if ft["properties"]["mode"] == "all")
    iso15_all = next(ft for ft in json.load(open(os.path.join(rm.DATA_DIR, "isochrones_15min.geojson"), encoding="utf-8"))["features"] if ft["properties"]["mode"] == "all")
    p_iso5 = json.load(open(os.path.join(rm.DATA_DIR, "isochrones_planned_5min.geojson"), encoding="utf-8"))["features"]
    p_iso15 = json.load(open(os.path.join(rm.DATA_DIR, "isochrones_planned_15min.geojson"), encoding="utf-8"))["features"]
    lines = json.load(open(os.path.join(rm.DATA_DIR, "lines.geojson"), encoding="utf-8"))["features"]
    p_lines = json.load(open(os.path.join(rm.DATA_DIR, "planned_lines.geojson"), encoding="utf-8"))["features"]
    stations = json.load(open(os.path.join(rm.DATA_DIR, "stations.geojson"), encoding="utf-8"))["features"]
    p_stations = json.load(open(os.path.join(rm.DATA_DIR, "planned_stations.geojson"), encoding="utf-8"))["features"]

    for slug, title, subtitle, bbox, zoom, label_st, show_m2, show_ikcu in PLANNED_VIEWS:
        t0 = time.time()
        print(f"Fetching basemap for {slug} (z={zoom})...")
        full_bbox, _ = rm.expand_bbox_to_aspect(bbox)
        mosaic, mosaic_ext = rm.fetch_basemap_mosaic(full_bbox, zoom)
        for show_nodes, folder in [(True, "with_nodes"), (False, "without_nodes")]:
            out_path = os.path.join(rm.OUT_DIR, folder, f"{slug}.png")
            render_planned_view(
                slug, title, subtitle, full_bbox, zoom, label_st, show_m2, show_ikcu,
                iso5_all, iso15_all, p_iso5, p_iso15, lines, p_lines, stations, p_stations,
                mosaic, mosaic_ext, show_nodes, out_path,
            )
        print(f"  Rendered {slug} (with & without nodes) in {time.time() - t0:.1f}s")

    print("\nAll planned impact renders complete!")


if __name__ == "__main__":
    main()
