"""Turn Riyadh Green Pulse's results into layers for ArcGIS Online.

    python build_data.py [path-or-url to the green-pulse data folder]

Writes:
  data/neighbourhoods.geojson  hexagons about 300 m across a side, with every summer's green cover and surface
                               temperature, measured from the full-resolution (33 m) layers
  data/city.csv                one row per summer

The published layers are colour images, so values are read back from the colours: green cover from the
NDVI layer's opacity (opacity 219+ is NDVI 0.2+, which reproduces the official city figures to 0.02%), and
surface temperature by matching each pixel to the nearest colour on the temperature ramp.
"""
from __future__ import annotations

import csv
import io
import json
import math
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image
from pyproj import Transformer
from scipy.spatial import cKDTree

SRC = sys.argv[1] if len(sys.argv) > 1 else "https://raw.githubusercontent.com/wadaln3ma/riyadh-green-pulse/main/web/public/data"
OUT = Path(__file__).parent / "data"
CELL_PX = 60            # the pipeline's 1.8 km name cells (riyadh-green-pulse/pipeline/pulse/run.py)
HEX_SIDE_M = 300        # hexagon side on the ground
GREEN_ALPHA = 219       # NDVI ≥ 0.2 in the pipeline's NDVI ramp
LST_STOPS = [(0.0, (255, 241, 168)), (0.3, (254, 178, 76)), (0.55, (240, 59, 32)), (0.8, (165, 15, 60)), (1.0, (73, 0, 60))]
LST_RANGE = (35.0, 60.0)
MIN_COVER = 0.6         # drop hexagons less than 60% inside the imagery (the ragged edge)


def read(name: str) -> bytes:
    if SRC.startswith("http"):
        with urllib.request.urlopen(f"{SRC}/{name}", timeout=60) as r:
            return r.read()
    return (Path(SRC) / name).read_bytes()


def image(name: str) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(read(name))).convert("RGBA"))


def lst_decoder():
    """Nearest colour on a finely sampled temperature ramp → °C."""
    t = np.linspace(0, 1, 2001)
    pos = [s[0] for s in LST_STOPS]
    rgb = np.stack([np.interp(t, pos, [s[1][c] for s in LST_STOPS]) for c in range(3)], axis=1)
    tree = cKDTree(rgb)

    def decode(rgba: np.ndarray) -> np.ndarray:
        flat = rgba.reshape(-1, 4)
        out = np.full(len(flat), np.nan, dtype="float32")
        ok = flat[:, 3] > 0
        _, idx = tree.query(flat[ok, :3].astype("float32"))
        out[ok] = LST_RANGE[0] + t[idx] * (LST_RANGE[1] - LST_RANGE[0])
        return out.reshape(rgba.shape[:2])

    return decode


def hex_index(x: np.ndarray, y: np.ndarray, size: float):
    """Axial coordinates of the pointy-top hexagon (side `size`) holding each point."""
    q = (math.sqrt(3) / 3 * x - y / 3) / size
    r = (2 / 3 * y) / size
    # cube rounding
    cx, cz = q, r
    cy = -cx - cz
    rx, ry, rz = np.round(cx), np.round(cy), np.round(cz)
    dx, dy, dz = np.abs(rx - cx), np.abs(ry - cy), np.abs(rz - cz)
    fix_x = (dx > dy) & (dx > dz)
    fix_y = ~fix_x & (dy > dz)
    rx = np.where(fix_x, -ry - rz, rx)
    rz = np.where(~fix_x & ~fix_y, -rx - ry, rz)
    return rx.astype(np.int64), rz.astype(np.int64)


def hex_ring(q: int, r: int, size: float):
    cx = size * math.sqrt(3) * (q + r / 2)
    cy = size * 1.5 * r
    pts = [(cx + size * math.cos(math.radians(60 * k - 30)), cy + size * math.sin(math.radians(60 * k - 30))) for k in range(6)]
    return pts + [pts[0]]  # counter-clockwise


def main():
    meta = json.loads(read("meta.json"))
    years = meta["years"]
    first, last = years[0], years[-1]

    to_merc = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    to_ll = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
    (l, t), (r, b) = to_merc.transform(*meta["corners"][0]), to_merc.transform(*meta["corners"][2])
    h, w = image(f"ndvi_{first}.webp").shape[:2]
    px, py = (r - l) / w, (t - b) / h

    # Web Mercator stretches distances by 1/cos(latitude); size hexagons in true ground metres.
    lat0 = (meta["bbox"][1] + meta["bbox"][3]) / 2
    size = HEX_SIDE_M / math.cos(math.radians(lat0))

    jj, ii = np.meshgrid(np.arange(w), np.arange(h))
    xs, ys = l + (jj + 0.5) * px, t - (ii + 0.5) * py
    hq, hr = hex_index(xs - l, ys - b, size)
    key = (hq - hq.min()) * 100000 + (hr - hr.min())
    keys, inv, counts = np.unique(key.ravel(), return_inverse=True, return_counts=True)
    n = len(keys)
    full_px = 3 * math.sqrt(3) / 2 * size * size / (px * py)

    decode = lst_decoder()
    green = np.zeros((len(years), n))
    lst = np.zeros((len(years), n))
    for k, y in enumerate(years):
        nd = image(f"ndvi_{y}.webp")[..., 3].ravel()
        green[k] = np.bincount(inv, weights=(nd >= GREEN_ALPHA), minlength=n) / counts
        lv = decode(image(f"lst_{y}.webp")).ravel()
        ok = np.isfinite(lv)
        lst[k] = np.bincount(inv[ok], weights=lv[ok], minlength=n) / np.maximum(np.bincount(inv[ok], minlength=n), 1)
        print(f"{y}: city green cover {100 * green[k] @ counts / counts.sum():.2f}% (official {100 * meta['city'][k]['greenCover']:.2f}%)")

    # Check the decoded temperatures against the pipeline's own 1.8 km cell means.
    lv = decode(image(f"lst_{last}.webp"))
    diffs = []
    for c in meta["cells"]:
        i, j = map(int, c["id"].split("-"))
        diffs.append(np.nanmean(lv[i * CELL_PX:(i + 1) * CELL_PX, j * CELL_PX:(j + 1) * CELL_PX]) - c["lst"][-1])
    print(f"temperature read back from colours: mean error {np.mean(diffs):+.2f} °C, max {np.max(np.abs(diffs)):.2f} °C over {len(diffs)} cells")

    names = {c["id"]: (c["name"], c["nameAr"]) for c in meta["cells"]}
    # Each hexagon's representative pixel: the first pixel of it, for looking up its 1.8 km cell's name.
    first_px = np.zeros(n, dtype=np.int64)
    first_px[inv[::-1]] = np.arange(inv.size)[::-1]

    q0, r0 = hq.min(), hr.min()
    features = []
    for idx in range(n):
        if counts[idx] < MIN_COVER * full_px:
            continue
        q, rr = int(keys[idx] // 100000 + q0), int(keys[idx] % 100000 + r0)
        ring = [to_ll.transform(l + x, b + y) for x, y in hex_ring(q, rr, size)]
        pi, pj = divmod(int(first_px[idx]), w)
        cx, cy = to_ll.transform(l + size * math.sqrt(3) * (q + rr / 2), b + size * 1.5 * rr)
        name, name_ar = names.get(f"{min(pi, h - 1) // CELL_PX}-{min(pj, w - 1) // CELL_PX}", (None, None))
        g = [round(100 * v, 1) for v in green[:, idx]]
        tt = [round(float(v), 2) for v in lst[:, idx]]
        props = {"hex_id": f"{q}_{rr}", "name": name or f"{cy:.3f}°N {cx:.3f}°E", "name_ar": name_ar or "", "named": 1 if name else 0}
        for k, y in enumerate(years):
            props[f"green_{y}"] = g[k]
        for k, y in enumerate(years):
            props[f"lst_{y}"] = tt[k]
        # Compare three-summer averages at each end, so one odd summer can't make the trend.
        props["green_then"] = round(sum(g[:3]) / 3, 1)
        props["green_now"] = round(sum(g[-3:]) / 3, 1)
        props["green_change"] = round(props["green_now"] - props["green_then"], 1)
        props["lst_avg"] = round(sum(tt) / len(tt), 2)
        features.append({"type": "Feature", "properties": props,
                         "geometry": {"type": "Polygon", "coordinates": [[[round(x, 6), round(y, 6)] for x, y in ring]]}})

    OUT.mkdir(exist_ok=True)
    (OUT / "neighbourhoods.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False, separators=(",", ":")))
    old = OUT / "districts.geojson"
    if old.exists():
        old.unlink()

    with open(OUT / "city.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["year", "green_cover_pct", "ndvi_mean", "lst_mean", "lst_green", "lst_bare", "cooling_c", "sentinel_days", "landsat_scenes"])
        for s in meta["city"]:
            wr.writerow([s["year"], round(100 * s["greenCover"], 2), s["ndviMean"], s["lstMean"], s["lstGreen"], s["lstBare"],
                         round(s["lstBare"] - s["lstGreen"], 2), s["sentinelDays"], s["landsatScenes"]])

    ch = np.array([f["properties"]["green_change"] for f in features])
    print(f"{len(features)} hexagons ({HEX_SIDE_M} m side); green change percentiles 1/5/50/90/95/99:",
          np.percentile(ch, [1, 5, 50, 90, 95, 99]).round(1), "| above +2 pts:", int((ch > 2).sum()), "below -2 pts:", int((ch < -2).sum()))
    la = np.array([f["properties"]["lst_avg"] for f in features])
    print("lst_avg percentiles 5/25/50/75/95:", np.percentile(la, [5, 25, 50, 75, 95]).round(1))


if __name__ == "__main__":
    main()
