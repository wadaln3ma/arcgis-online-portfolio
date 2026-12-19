"""Turn Riyadh Green Pulse's results into layers for ArcGIS Online.

    python build_data.py [path-or-url to the green-pulse data folder]

Writes data/districts.geojson (one polygon per ~1.8 km cell, with every year's NDVI and surface
temperature) and data/city.csv (one row per summer).
"""
from __future__ import annotations

import csv
import io
import json
import sys
import urllib.request
from pathlib import Path

from PIL import Image
from pyproj import Transformer

SRC = sys.argv[1] if len(sys.argv) > 1 else "https://raw.githubusercontent.com/wadaln3ma/riyadh-green-pulse/main/web/public/data"
OUT = Path(__file__).parent / "data"
CELL_PX = 60  # must match riyadh-green-pulse/pipeline/pulse/run.py


def read(name: str) -> bytes:
    if SRC.startswith("http"):
        with urllib.request.urlopen(f"{SRC}/{name}", timeout=60) as r:
            return r.read()
    return (Path(SRC) / name).read_bytes()


def main():
    meta = json.loads(read("meta.json"))
    years = meta["years"]
    first, last = years[0], years[-1]

    # Rebuild the exact pixel grid: the layer images share it, so their size gives the pixel size.
    w, h = Image.open(io.BytesIO(read(f"ndvi_{first}.webp"))).size
    to_merc = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    to_ll = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
    (l, t), (r, b) = to_merc.transform(*meta["corners"][0]), to_merc.transform(*meta["corners"][2])
    px, py = (r - l) / w, (t - b) / h
    cell_w, cell_h = CELL_PX * px, CELL_PX * py

    features = []
    for c in meta["cells"]:
        i, j = map(int, c["id"].split("-"))
        x0, y1 = l + j * cell_w, t - i * cell_h          # top-left corner of the cell
        ring = [to_ll.transform(x, y) for x, y in [(x0, y1), (x0 + cell_w, y1), (x0 + cell_w, y1 - cell_h), (x0, y1 - cell_h), (x0, y1)]]
        ring = [[round(x, 6), round(y, 6)] for x, y in ring]
        props = {
            "cell_id": c["id"],
            "name": c["name"] or f"Area at {c['lat']:.3f}N, {c['lon']:.3f}E",
            "name_ar": c["nameAr"] or "",
            "named": 1 if c["name"] else 0,
        }
        for k, y in enumerate(years):
            props[f"ndvi_{y}"] = c["ndvi"][k]
            props[f"lst_{y}"] = c["lst"][k]
        props["ndvi_change"] = round(c["ndvi"][-1] - c["ndvi"][0], 4)
        props["lst_change"] = round(c["lst"][-1] - c["lst"][0], 2)
        # A single summer's heat depends on that year's weather; the ten-year average shows which places run hot.
        props["lst_avg"] = round(sum(c["lst"]) / len(c["lst"]), 2)
        props["ndvi_avg"] = round(sum(c["ndvi"]) / len(c["ndvi"]), 4)
        props["green_now"] = 1 if c["ndvi"][-1] > meta["greenThreshold"] else 0
        # GeoJSON (RFC 7946) wants outer rings counter-clockwise; the ring above runs clockwise.
        features.append({"type": "Feature", "properties": props, "geometry": {"type": "Polygon", "coordinates": [ring[::-1]]}})

    OUT.mkdir(exist_ok=True)
    (OUT / "districts.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False))

    with open(OUT / "city.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["year", "green_cover_pct", "ndvi_mean", "lst_mean", "lst_green", "lst_bare", "cooling_c", "sentinel_days", "landsat_scenes"])
        for s in meta["city"]:
            wr.writerow([s["year"], round(100 * s["greenCover"], 2), s["ndviMean"], s["lstMean"], s["lstGreen"], s["lstBare"],
                         round(s["lstBare"] - s["lstGreen"], 2), s["sentinelDays"], s["landsatScenes"]])

    print(f"{len(features)} cells ({cell_w * 0.908:.0f} m wide on the ground), {len(meta['city'])} summers, {first}–{last}")


if __name__ == "__main__":
    main()
