"""Fetch Izmir transit routes and stations (metro, IZBAN urban rail, tram, ferry) from OSM Overpass API."""

import json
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

# Covers Izmir metropolitan area including full IZBAN corridor (Selcuk - Aliaga),
# Metro M1 (Kaymakamlik - Evka-3), Trams T1/T2/T3, and IZDENIZ ferry piers.
BBOX = "37.90,26.25,38.85,27.50"

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def overpass_query(query: str, timeout: int = 120) -> dict:
    """Execute an Overpass QL query with retry and endpoint fallback."""
    last_err = None
    for attempt in range(len(OVERPASS_URLS) * 2):
        url = OVERPASS_URLS[attempt % len(OVERPASS_URLS)]
        try:
            print(f"Querying {url} (attempt {attempt + 1})...")
            resp = requests.post(url, data={"data": query}, headers=HEADERS, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_err = exc
            print(f"  Failed: {exc}")
            time.sleep(3)
    raise RuntimeError(f"All Overpass endpoints failed: {last_err}")


def classify_mode(tags: dict) -> str:
    route = tags.get("route", "")
    name = (tags.get("name", "") or "").lower()
    operator = (tags.get("operator", "") or "").lower()
    network = (tags.get("network", "") or "").lower()
    combined = f"{name} {operator} {network}"

    if route == "subway" or "metro" in combined:
        return "metro"
    if route == "tram" or "tramvay" in combined or "tram" in combined:
        return "tram"
    if route == "ferry" or "izdeniz" in combined or "i̇zdeniz" in combined or "vapur" in combined:
        return "ferry"
    if "izban" in combined or "i̇zban" in combined or "banliyö" in combined:
        return "urban_rail"
    if route in ("train", "rail", "light_rail", "commuter"):
        return "other_rail"
    return "other"


def main():
    os.makedirs(DATA_DIR, exist_ok=True)

    query = f"""
    [out:json][timeout:120];
    (
      // Route relations for metro, tram, ferry, and urban rail (IZBAN)
      relation["route"="subway"]({BBOX});
      relation["route"="tram"]({BBOX});
      relation["route"="ferry"]({BBOX});
      relation["route"="train"]["network"~"İZBAN|IZBAN|İzmir|Izmir",i]({BBOX});
      relation["route"="train"]["operator"~"İZBAN|IZBAN",i]({BBOX});
      relation["route"="train"]["name"~"İZBAN|IZBAN",i]({BBOX});
      relation["route"="light_rail"]({BBOX});
      relation["route"="rail"]["name"~"İZBAN|IZBAN",i]({BBOX});

      // Individual station/stop nodes as backup & to capture entrances/terminals
      node["station"="subway"]({BBOX});
      node["railway"="station"]["subway"="yes"]({BBOX});
      node["railway"="tram_stop"]({BBOX});
      node["amenity"="ferry_terminal"]({BBOX});
      node["railway"="station"]["network"~"İZBAN|IZBAN",i]({BBOX});
      node["railway"="station"]["operator"~"İZBAN|IZBAN",i]({BBOX});
      node["railway"="halt"]["operator"~"İZBAN|IZBAN",i]({BBOX});
      node["public_transport"="station"]["subway"="yes"]({BBOX});
    );
    out geom;
    """

    raw = overpass_query(query, timeout=150)
    raw_path = os.path.join(DATA_DIR, "osm_transit_raw.json")
    with open(raw_path, "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False)

    elements = raw.get("elements", [])
    print(f"Fetched {len(elements)} OSM elements.")

    # Quick summary
    from collections import Counter
    rel_modes = Counter()
    node_types = Counter()
    for el in elements:
        tags = el.get("tags", {})
        if el["type"] == "relation":
            m = classify_mode(tags)
            rel_modes[m] += 1
            print(f"  REL [{m:10s}] {tags.get('ref', '')!r:6s} | {tags.get('name', '')} | op={tags.get('operator', '')} | net={tags.get('network', '')}")
        elif el["type"] == "node":
            key = (
                tags.get("station")
                or tags.get("railway")
                or tags.get("amenity")
                or tags.get("public_transport")
                or "unknown"
            )
            node_types[key] += 1

    print("\nRelation counts by mode:", dict(rel_modes))
    print("Standalone node counts:", dict(node_types))


if __name__ == "__main__":
    main()
