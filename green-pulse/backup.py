"""Save the definitions of everything in the "Riyadh Green Pulse" folder (web maps, dashboards,
StoryMaps) to items/, so the work lives in git and can be rebuilt in any ArcGIS Online account.

    In a notebook:  import backup; backup.run(GIS("home"))
    Locally:        python backup.py --user YOUR_USERNAME
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

FOLDER = "Riyadh Green Pulse"
KEEP = {"Web Map", "Dashboard", "StoryMap", "Web Experience"}


def run(gis, out: str | Path = Path(__file__).resolve().parent / "items"):
    out = Path(out)
    out.mkdir(exist_ok=True)
    f = gis.content.folders.get(FOLDER)
    if f is None:
        raise SystemExit(f'No folder called "{FOLDER}". Run publish.py first.')
    saved = 0
    for item in f.list():
        if item.type not in KEEP:
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", item.title.lower()).strip("-")
        record = {"title": item.title, "type": item.type, "id": item.id, "snippet": item.snippet,
                  "tags": item.tags, "url": item.homepage, "data": item.get_data()}
        (out / f"{item.type.lower().replace(' ', '-')}--{slug}.json").write_text(json.dumps(record, indent=2, ensure_ascii=False))
        print("Saved", item.type, item.title)
        saved += 1
    print(f"{saved} item definitions saved to {out}")


if __name__ == "__main__":
    from getpass import getpass

    from arcgis.gis import GIS

    p = argparse.ArgumentParser()
    p.add_argument("--url", default="https://ucd-cpe.maps.arcgis.com")
    p.add_argument("--user", required=True)
    a = p.parse_args()
    run(GIS(a.url, a.user, getpass(f"ArcGIS Online password for {a.user}: ")))
