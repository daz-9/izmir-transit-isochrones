# İzmir Transit Isochrone Map

**[Interactive Map →](https://daz-9.github.io/izmir-transit-isochrones/)**

Street-network walking isochrones for İzmir's rail and ferry network — **Metro (M1)**, **İZBAN**, **Tram (T1 / T2 / T3)**, and **İZDENİZ ferries** — built from OpenStreetMap data.

Instead of drawing simple circles around stations, every polygon is computed along the actual walkable street graph (at **4.8 km/h / 80 m/min**), so water, highways, rail yards, and large parks naturally cut into the walksheds:

- **5-minute walk** — 400 m (**23.41 km²** combined)
- **15-minute walk** — 1,200 m (**104.35 km²** combined)

---

## Broad Views

### Core Gulf
![İzmir Core Gulf transit isochrones with station nodes](renders/with_nodes/02_core_bay.png)

### Full Corridor (Aliağa – Selçuk)
![İzmir Full Corridor transit isochrones](renders/with_nodes/01_full_corridor.png)

---

## Urban District Close-Ups

### All of Konak District
| With Stations | Walksheds Only |
| --- | --- |
| ![All of Konak with stations](renders/with_nodes/09_all_konak.png) | ![All of Konak without stations](renders/without_nodes/09_all_konak.png) |

### Konak & Alsancak
| With Stations | Walksheds Only |
| --- | --- |
| ![Konak & Alsancak with stations](renders/with_nodes/03_konak_alsancak.png) | ![Konak & Alsancak without stations](renders/without_nodes/03_konak_alsancak.png) |

### Karşıyaka & Bostanlı
| With Stations | Walksheds Only |
| --- | --- |
| ![Karşıyaka & Bostanlı with stations](renders/with_nodes/04_karsiyaka_bostanli.png) | ![Karşıyaka & Bostanlı without stations](renders/without_nodes/04_karsiyaka_bostanli.png) |

### Bornova & Bayraklı
| With Stations | Walksheds Only |
| --- | --- |
| ![Bornova & Bayraklı with stations](renders/with_nodes/05_bornova_bayrakli.png) | ![Bornova & Bayraklı without stations](renders/without_nodes/05_bornova_bayrakli.png) |

### Balçova, Göztepe & Üçkuyular
| With Stations | Walksheds Only |
| --- | --- |
| ![Balçova, Göztepe & Üçkuyular with stations](renders/with_nodes/06_balcova_goztepe.png) | ![Balçova, Göztepe & Üçkuyular without stations](renders/without_nodes/06_balcova_goztepe.png) |

### Çiğli & Mavişehir
| With Stations | Walksheds Only |
| --- | --- |
| ![Çiğli & Mavişehir with stations](renders/with_nodes/07_cigli_mavisehir.png) | ![Çiğli & Mavişehir without stations](renders/without_nodes/07_cigli_mavisehir.png) |

### Şirinyer, Gaziemir & Airport
| With Stations | Walksheds Only |
| --- | --- |
| ![Şirinyer, Gaziemir & Airport with stations](renders/with_nodes/08_gaziemir_airport.png) | ![Şirinyer, Gaziemir & Airport without stations](renders/without_nodes/08_gaziemir_airport.png) |

---

## Planned / Under Construction Impact (Toggleable on Live Map)

### M2 Metro — Full Corridor (Üçyol → Buca → Fuar İzmir)
| With Stations | Walksheds Only |
| --- | --- |
| ![M2 Full Corridor with stations](renders/with_nodes/10_m2_full_buca_fuar.png) | ![M2 Full Corridor without stations](renders/without_nodes/10_m2_full_buca_fuar.png) |

### M2 Metro — Buca Center & DEÜ Tınaztepe
| With Stations | Walksheds Only |
| --- | --- |
| ![Buca Center & DEÜ Tınaztepe with stations](renders/with_nodes/11_m2_buca_center.png) | ![Buca Center & DEÜ Tınaztepe without stations](renders/without_nodes/11_m2_buca_center.png) |

### M2 Metro — Stage 2 (Çamlıpınar, Gediz & Fuar İzmir)
| With Stations | Walksheds Only |
| --- | --- |
| ![M2 Stage 2 with stations](renders/with_nodes/12_m2_stage2_fuar.png) | ![M2 Stage 2 without stations](renders/without_nodes/12_m2_stage2_fuar.png) |

### M2 Metro — Üçyol, Zafertepe & Şirinyer
| With Stations | Walksheds Only |
| --- | --- |
| ![Üçyol, Zafertepe & Şirinyer with stations](renders/with_nodes/13_m2_ucyol_sirinyer.png) | ![Üçyol, Zafertepe & Şirinyer without stations](renders/without_nodes/13_m2_ucyol_sirinyer.png) |

### Planned İKÇÜ İZBAN Station
| With Stations | Walksheds Only |
| --- | --- |
| ![Planned İKÇÜ İZBAN Station with stations](renders/with_nodes/14_ikcu_izban.png) | ![Planned İKÇÜ İZBAN Station without stations](renders/without_nodes/14_ikcu_izban.png) |

---

## Coverage Summary

Calculated over **225,041 OSM street nodes** and **263,141 edges** projected in `EPSG:32635` (UTM Zone 35N). All **126** operating stations and ferry piers snapped to the walkable network.

| Mode | Stops / Piers | 5-min Walk (400 m) | 15-min Walk (1,200 m) |
| --- | ---: | ---: | ---: |
| Metro (M1) | 24 | 5.59 km² | 35.01 km² |
| İZBAN (Urban Rail) | 41 | 8.80 km² | 61.80 km² |
| Tram (T1 / T2 / T3) | 50 | 9.71 km² | 33.26 km² |
| Ferry (İZDENİZ) | 11 | 1.72 km² | 14.66 km² |
| **Combined (operating)** | **126** | **23.41 km²** | **104.35 km²** |
| *M2 Metro (planned toggle)* | *14* | *3.57 km² (+3.21 net new)* | *22.26 km² (+14.30 net new)* |
| *İKÇÜ İZBAN (planned toggle)* | *1* | *0.24 km² (+0.24 net new)* | *1.88 km² (+1.25 net new)* |
| **Combined (with planned)** | **141** | **26.86 km² (+3.46 net new)** | **119.90 km² (+15.55 net new)** |

---

## Interactive Map & GIS Data

- **Live:** [daz-9.github.io/izmir-transit-isochrones](https://daz-9.github.io/izmir-transit-isochrones/)
- Or open [`izmir_transit_isochrones.html`](izmir_transit_isochrones.html) locally in any browser to toggle the 5-min / 15-min layers, filter by mode, switch between combined and mode-colored bands, and inspect individual stations. Uses keyless Esri basemaps so it works straight from disk.
- Clean GeoJSON outputs live in [`data/`](data/):
  - `isochrones_5min.geojson` & `isochrones_15min.geojson`
  - `stations.geojson` & `lines.geojson`
  - `stats.json`

## Data Notes

- **Operating lines by default:** proposed/under-construction metro stations are excluded from the baseline layer so Metro covers the 24 operating M1 stations.
- **Planned / under-construction toggles:** the interactive map includes optional toggles for **M2 Metro (Üçyol–Çamlıkule–Fuar İzmir, 14 stations)** using the real OSM `construction=subway` tunnel alignment, and the planned **Katip Çelebi Üniversitesi (İKÇÜ) İZBAN** station using the midpoint of the two mapped OSM platforms.
- **Ferries:** international Aegean routes and cargo piers (`Aliaport`, `Ulusoy`, etc.) were excluded.
- **Small interior holes:** some small gaps inside the walksheds are simply block-center artifacts from buffering perimeter streets (`38 m` / `45 m`) rather than missing streets; larger gaps correspond to real barriers like Kültürpark, Alsancak Port, rail yards, campuses, and steep hills.

## Running It Yourself

```bash
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt

python fetch_transit.py      # Download Izmir transit routes & stops from Overpass
python parse_transit.py      # Clean & deduplicate into GeoJSON
python fetch_streets.py      # Download walkable OSM street network around stations
python build_isochrones.py   # Compute 5-min and 15-min network walksheds
python build_map.py          # Generate interactive HTML map
python render_maps.py        # Render PNG sets (with & without station nodes)
```

*Note: `parse_transit.py` expects `data/osm_stop_tags.json` if enriching relation stop names that Overpass omits from `out geom;`.*

---

Data &copy; [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors · Basemaps &copy; Esri.
