"""Generate a self-contained interactive Leaflet HTML map for Izmir transit isochrones."""

import json
import os

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT_DIR, "data")
OUT_HTML = os.path.join(ROOT_DIR, "izmir_transit_isochrones.html")


def load_json(name):
    with open(os.path.join(DATA_DIR, name), "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    stations = load_json("stations.geojson")
    lines = load_json("lines.geojson")
    iso5 = load_json("isochrones_5min.geojson")
    iso15 = load_json("isochrones_15min.geojson")
    planned_stations = load_json("planned_stations.geojson")
    planned_lines = load_json("planned_lines.geojson")
    planned_iso5 = load_json("isochrones_planned_5min.geojson")
    planned_iso15 = load_json("isochrones_planned_15min.geojson")
    stats = load_json("stats.json")

    data_js_path = os.path.join(DATA_DIR, "map_data.js")
    with open(data_js_path, "w", encoding="utf-8") as f:
        f.write("window.STATIONS = " + json.dumps(stations, ensure_ascii=False) + ";\n")
        f.write("window.LINES = " + json.dumps(lines, ensure_ascii=False) + ";\n")
        f.write("window.ISO5 = " + json.dumps(iso5, ensure_ascii=False) + ";\n")
        f.write("window.ISO15 = " + json.dumps(iso15, ensure_ascii=False) + ";\n")
        f.write("window.PLANNED_STATIONS = " + json.dumps(planned_stations, ensure_ascii=False) + ";\n")
        f.write("window.PLANNED_LINES = " + json.dumps(planned_lines, ensure_ascii=False) + ";\n")
        f.write("window.PLANNED_ISO5 = " + json.dumps(planned_iso5, ensure_ascii=False) + ";\n")
        f.write("window.PLANNED_ISO15 = " + json.dumps(planned_iso15, ensure_ascii=False) + ";\n")
        f.write("window.STATS = " + json.dumps(stats, ensure_ascii=False) + ";\n")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>İzmir Transit Isochrone Map — 5 &amp; 15 min Walk</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body, #map {{ height: 100%; width: 100%; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif; }}
    body {{ background: #0f172a; color: #e2e8f0; }}

    .panel {{
      position: absolute;
      top: 16px;
      left: 16px;
      z-index: 1000;
      width: 315px;
      max-height: calc(100vh - 32px);
      overflow-y: auto;
      background: rgba(15, 23, 42, 0.90);
      backdrop-filter: blur(12px);
      -webkit-backdrop-filter: blur(12px);
      border: 1px solid rgba(148, 163, 184, 0.22);
      border-radius: 14px;
      padding: 16px 18px;
      box-shadow: 0 12px 32px rgba(0, 0, 0, 0.42);
      color: #f1f5f9;
      transition: transform 0.2s ease, opacity 0.2s ease;
    }}
    .panel.collapsed .panel-body {{ display: none; }}
    .panel-header {{
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 10px;
    }}
    .panel-header h1 {{
      font-size: 16px;
      font-weight: 700;
      letter-spacing: -0.01em;
      line-height: 1.25;
      color: #f8fafc;
    }}
    .subtitle {{
      font-size: 11.5px;
      color: #94a3b8;
      margin-top: 3px;
      line-height: 1.35;
    }}
    .toggle-btn {{
      background: rgba(148, 163, 184, 0.14);
      border: 1px solid rgba(148, 163, 184, 0.25);
      color: #e2e8f0;
      border-radius: 7px;
      padding: 4px 8px;
      font-size: 11px;
      cursor: pointer;
      flex-shrink: 0;
    }}
    .toggle-btn:hover {{ background: rgba(148, 163, 184, 0.26); }}

    .section {{
      margin-top: 14px;
      padding-top: 12px;
      border-top: 1px solid rgba(148, 163, 184, 0.16);
    }}
    .section-title {{
      font-size: 10.5px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: #94a3b8;
      margin-bottom: 8px;
    }}

    .check-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 4px 2px;
      font-size: 12.5px;
      cursor: pointer;
      user-select: none;
    }}
    .check-row:hover {{ color: #ffffff; }}
    .check-left {{
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .check-row input[type="checkbox"] {{
      accent-color: #38bdf8;
      width: 14px;
      height: 14px;
      cursor: pointer;
    }}
    .swatch {{
      display: inline-block;
      width: 13px;
      height: 13px;
      border-radius: 4px;
      flex-shrink: 0;
    }}
    .swatch.dot {{
      width: 10px;
      height: 10px;
      border-radius: 50%;
      border: 1.5px solid rgba(255,255,255,0.85);
    }}
    .badge {{
      font-size: 11px;
      color: #94a3b8;
      font-variant-numeric: tabular-nums;
    }}

    .seg-group {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 6px;
    }}
    .seg-group.three {{ grid-template-columns: 1fr 1fr 1fr; }}
    .seg-btn {{
      background: rgba(30, 41, 59, 0.85);
      border: 1px solid rgba(148, 163, 184, 0.22);
      color: #cbd5e1;
      border-radius: 7px;
      padding: 6px 8px;
      font-size: 11.5px;
      font-weight: 600;
      cursor: pointer;
      text-align: center;
      transition: all 0.15s ease;
    }}
    .seg-btn:hover {{ border-color: rgba(56, 189, 248, 0.55); color: #f8fafc; }}
    .seg-btn.active {{
      background: rgba(56, 189, 248, 0.20);
      border-color: #38bdf8;
      color: #e0f2fe;
    }}

    .stats-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }}
    .stat-card {{
      background: rgba(30, 41, 59, 0.65);
      border: 1px solid rgba(148, 163, 184, 0.14);
      border-radius: 9px;
      padding: 8px 10px;
    }}
    .stat-val {{
      font-size: 16px;
      font-weight: 700;
      color: #f8fafc;
      font-variant-numeric: tabular-nums;
    }}
    .stat-lbl {{
      font-size: 10.5px;
      color: #94a3b8;
      margin-top: 1px;
    }}
    .footnote {{
      font-size: 10.5px;
      color: #64748b;
      margin-top: 10px;
      line-height: 1.4;
    }}

    .leaflet-popup-content-wrapper {{
      background: rgba(15, 23, 42, 0.94);
      color: #f1f5f9;
      border: 1px solid rgba(148, 163, 184, 0.25);
      border-radius: 10px;
      box-shadow: 0 8px 24px rgba(0,0,0,0.45);
    }}
    .leaflet-popup-tip {{ background: rgba(15, 23, 42, 0.94); }}
    .leaflet-popup-content {{ margin: 10px 12px; font-size: 12.5px; line-height: 1.45; }}
    .popup-mode {{
      display: inline-block;
      font-size: 10px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      padding: 2px 6px;
      border-radius: 4px;
      margin-bottom: 4px;
      color: #0f172a;
    }}
    .leaflet-control-zoom {{
      border: 1px solid rgba(148, 163, 184, 0.25) !important;
      border-radius: 10px !important;
      overflow: hidden;
    }}
    .leaflet-control-zoom a {{
      background: rgba(15, 23, 42, 0.88) !important;
      color: #f1f5f9 !important;
      border-color: rgba(148, 163, 184, 0.18) !important;
    }}
    .leaflet-control-zoom a:hover {{
      background: rgba(30, 41, 59, 0.95) !important;
    }}
  </style>
</head>
<body>
  <div id="map"></div>

  <div class="panel" id="panel">
    <div class="panel-header">
      <div>
        <h1>İzmir Transit Isochrones</h1>
        <div class="subtitle">Street-network walking sheds from OSM data<br/>Metro · İZBAN · Tram · Ferry</div>
      </div>
      <button class="toggle-btn" id="collapseBtn" title="Toggle panel">Hide</button>
    </div>

    <div class="panel-body">
      <div class="section">
        <div class="section-title">Walking Time Groups</div>
        <label class="check-row">
          <span class="check-left">
            <input type="checkbox" id="chk5" checked />
            <span class="swatch" style="background:#f97316; border:1px solid #fdba74;"></span>
            <span>5 min walk (400 m)</span>
          </span>
          <span class="badge" id="area5Badge"></span>
        </label>
        <label class="check-row">
          <span class="check-left">
            <input type="checkbox" id="chk15" checked />
            <span class="swatch" style="background:#38bdf8; border:1px solid #bae6fd;"></span>
            <span>15 min walk (1,200 m)</span>
          </span>
          <span class="badge" id="area15Badge"></span>
        </label>
      </div>

      <div class="section">
        <div class="section-title">Isochrone Coloring</div>
        <div class="seg-group">
          <button class="seg-btn active" id="styleCombined">Combined Bands</button>
          <button class="seg-btn" id="styleByMode">Color by Mode</button>
        </div>
      </div>

      <div class="section">
        <div class="section-title">Transit Modes</div>
        <label class="check-row">
          <span class="check-left">
            <input type="checkbox" class="mode-chk" value="metro" checked />
            <span class="swatch dot" style="background:#ef4444;"></span>
            <span>Metro (M1)</span>
          </span>
          <span class="badge" id="cnt-metro"></span>
        </label>
        <label class="check-row">
          <span class="check-left">
            <input type="checkbox" class="mode-chk" value="urban_rail" checked />
            <span class="swatch dot" style="background:#3b82f6;"></span>
            <span>İZBAN (Urban Rail)</span>
          </span>
          <span class="badge" id="cnt-urban_rail"></span>
        </label>
        <label class="check-row">
          <span class="check-left">
            <input type="checkbox" class="mode-chk" value="tram" checked />
            <span class="swatch dot" style="background:#22c55e;"></span>
            <span>Tram (T1 / T2 / T3)</span>
          </span>
          <span class="badge" id="cnt-tram"></span>
        </label>
        <label class="check-row">
          <span class="check-left">
            <input type="checkbox" class="mode-chk" value="ferry" checked />
            <span class="swatch dot" style="background:#eab308;"></span>
            <span>Ferry (İZDENİZ)</span>
          </span>
          <span class="badge" id="cnt-ferry"></span>
        </label>
      </div>

      <div class="section">
        <div class="section-title">Planned / Under Construction</div>
        <label class="check-row">
          <span class="check-left">
            <input type="checkbox" id="chkPlannedM2" />
            <span class="swatch dot" style="background:#a855f7;"></span>
            <span>M2 Metro (Üçyol–Fuar İzmir)</span>
          </span>
          <span class="badge" id="cnt-planned-m2"></span>
        </label>
        <label class="check-row">
          <span class="check-left">
            <input type="checkbox" id="chkPlannedIKCU" />
            <span class="swatch dot" style="background:#06b6d4;"></span>
            <span>İKÇÜ İZBAN Station</span>
          </span>
          <span class="badge">1 stop</span>
        </label>
      </div>

      <div class="section">
        <div class="section-title">Overlays</div>
        <label class="check-row">
          <span class="check-left">
            <input type="checkbox" id="chkLines" checked />
            <span>Transit routes</span>
          </span>
        </label>
        <label class="check-row">
          <span class="check-left">
            <input type="checkbox" id="chkStations" checked />
            <span>Stations &amp; piers</span>
          </span>
        </label>
      </div>

      <div class="section">
        <div class="section-title">View</div>
        <div class="seg-group three">
          <button class="seg-btn active" id="viewCore">Core</button>
          <button class="seg-btn" id="viewM2">Buca / M2</button>
          <button class="seg-btn" id="viewFull">Full</button>
        </div>
        <div class="seg-group three" style="margin-top:6px;">
          <button class="seg-btn active" id="baseDark">Dark</button>
          <button class="seg-btn" id="baseLight">Light</button>
          <button class="seg-btn" id="baseOsm">Streets</button>
        </div>
      </div>

      <div class="section">
        <div class="section-title">Coverage Summary</div>
        <div class="stats-grid">
          <div class="stat-card">
            <div class="stat-val" id="stat5">—</div>
            <div class="stat-lbl">5-min walkshed (km²)</div>
          </div>
          <div class="stat-card">
            <div class="stat-val" id="stat15">—</div>
            <div class="stat-lbl">15-min walkshed (km²)</div>
          </div>
        </div>
        <div class="footnote">
          Walking speed: <strong>{stats['walk_speed_kmh']} km/h</strong> ({stats['walk_speed_m_min']:.0f} m/min) along OSM walkable streets &amp; paths. Network projected in EPSG:32635 (UTM 35N). Data &copy; OpenStreetMap contributors.
        </div>
      </div>
    </div>
  </div>

  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script src="data/map_data.js"></script>
  <script>
    const STATIONS = window.STATIONS;
    const LINES = window.LINES;
    const ISO5 = window.ISO5;
    const ISO15 = window.ISO15;
    const PLANNED_STATIONS = window.PLANNED_STATIONS;
    const PLANNED_LINES = window.PLANNED_LINES;
    const PLANNED_ISO5 = window.PLANNED_ISO5;
    const PLANNED_ISO15 = window.PLANNED_ISO15;
    const STATS = window.STATS;

    const MODE_META = {{
      metro:        {{ label: "Metro",          color: "#ef4444" }},
      urban_rail:   {{ label: "İZBAN",          color: "#3b82f6" }},
      tram:         {{ label: "Tram",           color: "#22c55e" }},
      ferry:        {{ label: "Ferry",          color: "#eab308" }},
      planned_m2:   {{ label: "M2 (Planned)",   color: "#a855f7" }},
      planned_ikcu: {{ label: "İKÇÜ (Planned)", color: "#06b6d4" }}
    }};

    const map = L.map("map", {{
      center: [38.43, 27.13],
      zoom: 12,
      zoomControl: false,
      preferCanvas: true
    }});
    L.control.zoom({{ position: "topright" }}).addTo(map);
    L.control.scale({{ position: "bottomright", imperial: false }}).addTo(map);

    const basemaps = {{
      dark: L.layerGroup([
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}", {{
          attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
          maxNativeZoom: 16,
          maxZoom: 19
        }}),
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{{z}}/{{y}}/{{x}}", {{
          maxNativeZoom: 16,
          maxZoom: 19,
          opacity: 0.85
        }})
      ]),
      light: L.layerGroup([
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}", {{
          attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
          maxNativeZoom: 16,
          maxZoom: 19
        }}),
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{{z}}/{{y}}/{{x}}", {{
          maxNativeZoom: 16,
          maxZoom: 19,
          opacity: 0.9
        }})
      ]),
      osm: L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{{z}}/{{y}}/{{x}}", {{
        attribution: "Tiles &copy; Esri &mdash; Source: Esri, TomTom, OSM contributors",
        maxNativeZoom: 18,
        maxZoom: 19
      }})
    }};
    basemaps.dark.addTo(map);

    // Panes for crisp stacking order
    map.createPane("iso15Pane").style.zIndex = 350;
    map.createPane("iso5Pane").style.zIndex = 360;
    map.createPane("linesPane").style.zIndex = 420;
    map.createPane("stationsPane").style.zIndex = 450;

    const layerIso15 = L.layerGroup().addTo(map);
    const layerIso5 = L.layerGroup().addTo(map);
    const layerLines = L.layerGroup().addTo(map);
    const layerStations = L.layerGroup().addTo(map);

    let colorStyle = "combined"; // "combined" | "byMode"

    function getActiveModes() {{
      const set = new Set();
      document.querySelectorAll(".mode-chk").forEach(el => {{
        if (el.checked) set.add(el.value);
      }});
      return set;
    }}

    function renderStats() {{
      const showM2 = document.getElementById("chkPlannedM2").checked;
      const showIKCU = document.getElementById("chkPlannedIKCU").checked;
      const base5 = (STATS.area_km2["5"] && STATS.area_km2["5"].all) || 0;
      const base15 = (STATS.area_km2["15"] && STATS.area_km2["15"].all) || 0;
      let a5 = base5;
      let a15 = base15;
      const g5 = (STATS.net_gain_by_planned && STATS.net_gain_by_planned["5"]) || {{ planned_m2: 3.21, planned_ikcu: 0.24, both: 3.46 }};
      const g15 = (STATS.net_gain_by_planned && STATS.net_gain_by_planned["15"]) || {{ planned_m2: 14.30, planned_ikcu: 1.25, both: 15.55 }};
      if (showM2 && showIKCU) {{
        a5 = base5 + g5.both;
        a15 = base15 + g15.both;
      }} else if (showM2) {{
        a5 = base5 + g5.planned_m2;
        a15 = base15 + g15.planned_m2;
      }} else if (showIKCU) {{
        a5 = base5 + g5.planned_ikcu;
        a15 = base15 + g15.planned_ikcu;
      }}
      const delta5 = a5 - base5;
      const delta15 = a15 - base15;
      document.getElementById("area5Badge").textContent = base5.toFixed(1) + " km²";
      document.getElementById("area15Badge").textContent = base15.toFixed(1) + " km²";
      document.getElementById("stat5").textContent = delta5 > 0.05 ? `${{a5.toFixed(1)}} (+${{delta5.toFixed(1)}})` : a5.toFixed(1);
      document.getElementById("stat15").textContent = delta15 > 0.05 ? `${{a15.toFixed(1)}} (+${{delta15.toFixed(1)}})` : a15.toFixed(1);
      ["metro", "urban_rail", "tram", "ferry"].forEach(m => {{
        const c = (STATS.station_counts && STATS.station_counts[m]) || 0;
        const el = document.getElementById("cnt-" + m);
        if (el) el.textContent = c + " stops";
      }});
      const m2El = document.getElementById("cnt-planned-m2");
      if (m2El) m2El.textContent = ((STATS.planned_station_counts && STATS.planned_station_counts.planned_m2) || 14) + " stops";
    }}

    function renderIsochrones() {{
      layerIso15.clearLayers();
      layerIso5.clearLayers();
      const show5 = document.getElementById("chk5").checked;
      const show15 = document.getElementById("chk15").checked;
      const activeModes = getActiveModes();
      const allSelected = activeModes.size === 4;

      function addGroup(geojson, groupLayer, minutes, paneName) {{
        const isCombined = colorStyle === "combined" && allSelected;
        const feats = geojson.features.filter(ft => {{
          const m = ft.properties.mode;
          if (isCombined) return m === "all";
          return activeModes.has(m);
        }});

        feats.forEach(ft => {{
          const m = ft.properties.mode;
          let fillColor, strokeColor, fillOpacity, weight;
          if (colorStyle === "combined") {{
            if (minutes === 15) {{
              fillColor = "#38bdf8";
              strokeColor = "#0284c7";
              fillOpacity = allSelected ? 0.24 : 0.19;
              weight = 1.2;
            }} else {{
              fillColor = "#f97316";
              strokeColor = "#ea580c";
              fillOpacity = allSelected ? 0.44 : 0.34;
              weight = 1.3;
            }}
          }} else {{
            const baseCol = (MODE_META[m] && MODE_META[m].color) || "#38bdf8";
            fillColor = baseCol;
            strokeColor = baseCol;
            fillOpacity = minutes === 15 ? 0.20 : 0.42;
            weight = minutes === 15 ? 1.0 : 1.4;
          }}

          L.geoJSON(ft, {{
            pane: paneName,
            style: {{
              color: strokeColor,
              weight: weight,
              opacity: 0.85,
              fillColor: fillColor,
              fillOpacity: fillOpacity
            }},
            onEachFeature: (f, layer) => {{
              layer.bindTooltip(
                `<strong>${{f.properties.label}}</strong><br/>Area: ${{f.properties.area_km2}} km²`,
                {{ sticky: true }}
              );
            }}
          }}).addTo(groupLayer);
        }});
      }}

      if (show15) addGroup(ISO15, layerIso15, 15, "iso15Pane");
      if (show5) addGroup(ISO5, layerIso5, 5, "iso5Pane");

      // Planned layers (M2 & IKCU)
      const showM2 = document.getElementById("chkPlannedM2").checked;
      const showIKCU = document.getElementById("chkPlannedIKCU").checked;
      function addPlannedGroup(geojson, groupLayer, minutes, paneName) {{
        geojson.features.forEach(ft => {{
          const m = ft.properties.mode;
          if ((m === "planned_m2" && !showM2) || (m === "planned_ikcu" && !showIKCU)) return;
          if (m !== "planned_m2" && m !== "planned_ikcu") return;
          const col = MODE_META[m].color;
          L.geoJSON(ft, {{
            pane: paneName,
            style: {{
              color: col,
              weight: minutes === 15 ? 1.5 : 1.8,
              dashArray: "5,4",
              opacity: 0.92,
              fillColor: col,
              fillOpacity: minutes === 15 ? 0.22 : 0.44
            }},
            onEachFeature: (f, layer) => {{
              layer.bindTooltip(
                `<strong>${{f.properties.label}}</strong><br/>Area: ${{f.properties.area_km2}} km²`,
                {{ sticky: true }}
              );
            }}
          }}).addTo(groupLayer);
        }});
      }}
      if (show15 && (showM2 || showIKCU)) addPlannedGroup(PLANNED_ISO15, layerIso15, 15, "iso15Pane");
      if (show5 && (showM2 || showIKCU)) addPlannedGroup(PLANNED_ISO5, layerIso5, 5, "iso5Pane");
    }}

    function renderLines() {{
      layerLines.clearLayers();
      if (!document.getElementById("chkLines").checked) return;
      const activeModes = getActiveModes();
      LINES.features.forEach(ft => {{
        const m = ft.properties.mode;
        if (!activeModes.has(m)) return;
        const meta = MODE_META[m] || {{ label: m, color: "#94a3b8" }};
        L.geoJSON(ft, {{
          pane: "linesPane",
          style: {{
            color: meta.color,
            weight: m === "ferry" ? 2.2 : 2.6,
            opacity: m === "ferry" ? 0.8 : 0.92,
            dashArray: m === "ferry" ? "6,6" : null
          }},
          onEachFeature: (f, layer) => {{
            layer.bindTooltip(
              `<strong>${{meta.label}}</strong>: ${{f.properties.name || ""}}`,
              {{ sticky: true }}
            );
          }}
        }}).addTo(layerLines);
      }});
      if (document.getElementById("chkPlannedM2").checked) {{
        PLANNED_LINES.features.forEach(ft => {{
          L.geoJSON(ft, {{
            pane: "linesPane",
            style: {{
              color: "#a855f7",
              weight: 3.0,
              opacity: 0.95,
              dashArray: "7,6"
            }},
            onEachFeature: (f, layer) => {{
              layer.bindTooltip(`<strong>M2 (Under Construction)</strong>: ${{f.properties.name || ""}}`, {{ sticky: true }});
            }}
          }}).addTo(layerLines);
        }});
      }}
    }}

    function renderStations() {{
      layerStations.clearLayers();
      if (!document.getElementById("chkStations").checked) return;
      const activeModes = getActiveModes();
      const showM2 = document.getElementById("chkPlannedM2").checked;
      const showIKCU = document.getElementById("chkPlannedIKCU").checked;
      const allStations = STATIONS.features.concat(
        PLANNED_STATIONS.features.filter(ft => {{
          const m = ft.properties.mode;
          return (m === "planned_m2" && showM2) || (m === "planned_ikcu" && showIKCU);
        }})
      );
      allStations.forEach(ft => {{
        const m = ft.properties.mode;
        if (!ft.properties.planned && !activeModes.has(m)) return;
        const meta = MODE_META[m] || {{ label: m, color: "#cbd5e1" }};
        const [lon, lat] = ft.geometry.coordinates;
        const marker = L.circleMarker([lat, lon], {{
          pane: "stationsPane",
          radius: m === "tram" ? 3.8 : 5.2,
          fillColor: meta.color,
          color: "#ffffff",
          weight: 1.4,
          opacity: 0.95,
          fillOpacity: 1
        }});
        const linesText = (ft.properties.lines && ft.properties.lines.length)
          ? `<div style="margin-top:3px;color:#94a3b8;font-size:11px;">${{ft.properties.lines.join("<br/>")}}</div>`
          : "";
        marker.bindPopup(
          `<span class="popup-mode" style="background:${{meta.color}};">${{meta.label}}</span><br/>` +
          `<strong>${{ft.properties.name}}</strong>${{linesText}}`
        );
        marker.bindTooltip(`${{ft.properties.name}} (${{meta.label}})`);
        marker.addTo(layerStations);
      }});
    }}

    function refreshAll() {{
      renderStats();
      renderIsochrones();
      renderLines();
      renderStations();
    }}

    // Wire controls
    document.getElementById("chk5").addEventListener("change", renderIsochrones);
    document.getElementById("chk15").addEventListener("change", renderIsochrones);
    document.getElementById("chkLines").addEventListener("change", renderLines);
    document.getElementById("chkStations").addEventListener("change", renderStations);
    document.getElementById("chkPlannedM2").addEventListener("change", refreshAll);
    document.getElementById("chkPlannedIKCU").addEventListener("change", refreshAll);
    document.querySelectorAll(".mode-chk").forEach(el => el.addEventListener("change", refreshAll));

    document.getElementById("styleCombined").addEventListener("click", () => {{
      colorStyle = "combined";
      document.getElementById("styleCombined").classList.add("active");
      document.getElementById("styleByMode").classList.remove("active");
      renderIsochrones();
    }});
    document.getElementById("styleByMode").addEventListener("click", () => {{
      colorStyle = "byMode";
      document.getElementById("styleByMode").classList.add("active");
      document.getElementById("styleCombined").classList.remove("active");
      renderIsochrones();
    }});

    document.getElementById("viewCore").addEventListener("click", () => {{
      map.flyTo([38.43, 27.13], 12);
      ["viewCore", "viewM2", "viewFull"].forEach(id => document.getElementById(id).classList.toggle("active", id === "viewCore"));
    }});
    document.getElementById("viewM2").addEventListener("click", () => {{
      map.flyTo([38.378, 27.156], 13);
      ["viewCore", "viewM2", "viewFull"].forEach(id => document.getElementById(id).classList.toggle("active", id === "viewM2"));
    }});
    document.getElementById("viewFull").addEventListener("click", () => {{
      const bounds = L.geoJSON(STATIONS).getBounds();
      map.flyToBounds(bounds.pad(0.08));
      ["viewCore", "viewM2", "viewFull"].forEach(id => document.getElementById(id).classList.toggle("active", id === "viewFull"));
    }});

    function setBasemap(key, btnId) {{
      Object.values(basemaps).forEach(b => map.removeLayer(b));
      basemaps[key].addTo(map);
      ["baseDark", "baseLight", "baseOsm"].forEach(id => {{
        document.getElementById(id).classList.toggle("active", id === btnId);
      }});
    }}
    document.getElementById("baseDark").addEventListener("click", () => setBasemap("dark", "baseDark"));
    document.getElementById("baseLight").addEventListener("click", () => setBasemap("light", "baseLight"));
    document.getElementById("baseOsm").addEventListener("click", () => setBasemap("osm", "baseOsm"));

    document.getElementById("collapseBtn").addEventListener("click", () => {{
      const p = document.getElementById("panel");
      const collapsed = p.classList.toggle("collapsed");
      document.getElementById("collapseBtn").textContent = collapsed ? "Menu" : "Hide";
    }});

    renderStats();
    refreshAll();
  </script>
</body>
</html>
"""

    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    size_kb = os.path.getsize(OUT_HTML) / 1024
    js_kb = os.path.getsize(data_js_path) / 1024
    print(f"Generated {OUT_HTML} ({size_kb:.1f} KB) + {data_js_path} ({js_kb:.1f} KB)")


if __name__ == "__main__":
    main()
