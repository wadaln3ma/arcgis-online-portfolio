"""Publish Riyadh Green Pulse to ArcGIS Online: two hosted layers and a styled web map.

In an ArcGIS Online notebook (no password needed):
    from arcgis.gis import GIS
    import publish
    publish.run(GIS("home"))

On your own computer:
    pip install arcgis
    python publish.py --url https://ucd-cpe.maps.arcgis.com --user YOUR_USERNAME

Running it again updates the same items in place (same IDs), so dashboards and StoryMaps built
on them keep working.
"""
from __future__ import annotations

import argparse
import json
import re
import tempfile
import urllib.request
from pathlib import Path

RAW = "https://raw.githubusercontent.com/wadaln3ma/arcgis-online-portfolio/main/green-pulse/data"
FOLDER = "Riyadh Green Pulse"
TAGS = ["Riyadh", "Sentinel-2", "Landsat", "NDVI", "urban heat", "remote sensing", "green-pulse"]
YEARS = list(range(2017, 2027))
CREDIT = "Copernicus Sentinel-2 (ESA) and Landsat 8–9 (USGS/NASA) via Microsoft Planetary Computer; names © OpenStreetMap contributors. Analysis: Abdulrahman Hamad."
EXTENT = [[46.50, 24.55], [46.90, 24.95]]

TITLES = {
    "hexes": "Riyadh Green Pulse – neighbourhoods",
    "city": "Riyadh Green Pulse – city by summer",
    "map": "Riyadh Green Pulse – where Riyadh got greener",
}
OLD_TITLES = ["Riyadh Green Pulse – districts"]  # replaced by the hexagons; delete by hand if you like


def data_file(name: str) -> str:
    """Use the file next to this script if it exists, otherwise download it from GitHub."""
    local = Path(__file__).resolve().parent / "data" / name if "__file__" in globals() else Path("data") / name
    if local.exists():
        return str(local)
    out = Path(tempfile.gettempdir()) / name
    urllib.request.urlretrieve(f"{RAW}/{name}", out)
    return str(out)


def find(gis, title: str, item_type: str):
    me = gis.users.me.username
    for it in gis.content.search(f'title:"{title}" AND owner:{me}', item_type=item_type, max_items=20):
        if it.title == title:
            return it
    return None


def folder(gis):
    return gis.content.folders.create(FOLDER, exist_ok=True)


def share_public(item):
    item.sharing.sharing_level = "EVERYONE"


def publish_layer(gis, title: str, path: str, kind: str, description: str):
    """Create the hosted layer on the first run; overwrite its data on later runs."""
    from arcgis.features import FeatureLayerCollection
    from arcgis.gis import ItemProperties, ItemTypeEnum

    service = find(gis, title, "Feature Layer")
    if service:
        print(f"Updating {title} …")
        FeatureLayerCollection.fromitem(service).manager.overwrite(path)
        return service

    print(f"Publishing {title} …")
    item_type = ItemTypeEnum.GEOJSON if kind == "geojson" else ItemTypeEnum.CSV
    props = ItemProperties(title=title + " (source)", item_type=item_type, tags=TAGS, snippet=description, access_information=CREDIT)
    source = folder(gis).add(props, file=path).result()
    # Service names are unique across the whole organisation, so include the username.
    name = re.sub(r"\W+", "_", f"{title}_{gis.users.me.username}").strip("_")[:120]
    params = {"name": name}
    if kind == "csv":
        params.update({"type": "csv", "locationType": "none"})
    service = source.publish(publish_parameters=params)
    service.update(item_properties={"title": title, "snippet": description, "description": description,
                                    "accessInformation": CREDIT, "tags": ",".join(TAGS)})
    share_public(service)
    return service


NONE = (0, 0, 0, 0)


def fill(rgba):
    # No outlines: neighbouring hexagons merge into smooth patches instead of a grid.
    return {"type": "esriSFS", "style": "esriSFSSolid", "color": list(rgba),
            "outline": {"type": "esriSLS", "style": "esriSLSNull", "color": [0, 0, 0, 0], "width": 0}}


def class_breaks(field: str, breaks: list[tuple[float, float, str, tuple]]):
    # Classes with a transparent colour are left out, so the base map shows through
    # (they are still clickable and counted, just not drawn).
    return {"type": "classBreaks", "field": field, "minValue": breaks[0][0],
            "classBreakInfos": [{"classMinValue": lo, "classMaxValue": hi, "label": label, "symbol": fill(color)}
                                for lo, hi, label, color in breaks if color != NONE]}


# Green cover is the share of each hexagon with NDVI ≥ 0.2 (irrigated plants). "Then" and "now" are
# three-summer averages (2017–19, 2024–26), so one odd summer can't make a trend. Classes: see README.
GREEN_CHANGE = class_breaks("green_change", [
    (-100, -2, "Lost green (more than 2 points)", (191, 112, 32, 225)),
    (-2, 2, "About the same", NONE),
    (2, 5, "+2 to 5 points", (161, 217, 155, 175)),
    (5, 10, "+5 to 10 points", (65, 171, 93, 215)),
    (10, 20, "+10 to 20 points", (0, 136, 62, 240)),
    (20, 100, "More than +20 points", (0, 90, 36, 250)),
])
GREEN_NOW = class_breaks("green_now", [
    (0, 2, "Under 2%", NONE),
    (2, 10, "2 – 10%", (161, 217, 155, 160)),
    (10, 25, "10 – 25%", (65, 171, 93, 205)),
    (25, 50, "25 – 50%", (0, 136, 62, 235)),
    (50, 100, "Over half green", (0, 90, 36, 250)),
])
# Heat as a smooth ramp, stretched between the 5th and 95th percentiles of the ten-summer averages.
HEAT_AVERAGE = {
    "type": "simple", "label": "Neighbourhood", "symbol": fill((255, 255, 255, 255)),
    "visualVariables": [{"type": "colorInfo", "field": "lst_avg", "stops": [
        {"value": 49.7, "color": [255, 241, 168, 200], "label": "49.7 °C (coolest 5%)"},
        {"value": 51.0, "color": [254, 178, 76, 210]},
        {"value": 52.0, "color": [240, 59, 32, 215], "label": "52 °C"},
        {"value": 53.5, "color": [165, 15, 60, 225]},
        {"value": 55.1, "color": [73, 0, 60, 235], "label": "55.1 °C (hottest 5%)"},
    ]}],
}

# Arcade for the pop-ups: words a reader understands, not just field values.
ARCADE = [
    {"name": "trend", "title": "Green trend", "returnType": "string", "expression": """
var c = $feature.green_change;
When(c >= 10, "Much greener than in 2017",
     c >= 2,  "Greener than in 2017",
     c <= -2, "Less green than in 2017",
     "About as green as in 2017")"""},
    {"name": "heat_rank", "title": "Heat compared with the city", "returnType": "string", "expression": """
// What share of the city's neighbourhoods run cooler than this one, over ten summers?
var all = FeatureSetByName($map, "Summer surface heat, 2017–2026", ["lst_avg"], false);
var cooler = Count(Filter(all, "lst_avg < " + Text($feature.lst_avg, "0.00")));
"Hotter than " + Round(100 * cooler / Count(all)) + "% of the city"
"""},
]


def popup(with_rank: bool = True):
    """with_rank=False for the layer item itself: its pop-up can't see the map's other layers."""
    green_fields = [f"green_{y}" for y in YEARS]
    lst_fields = [f"lst_{y}" for y in YEARS]
    field_infos = [{"fieldName": f, "label": f"{f[-4:]}", "format": {"places": 1}} for f in green_fields + lst_fields] + \
                  [{"fieldName": k, "format": {"places": 1}} for k in ("green_then", "green_now", "green_change", "lst_avg")]
    return {
        "title": "{name}",
        "expressionInfos": ARCADE if with_rank else ARCADE[:1],
        "fieldInfos": field_infos,
        "popupElements": [
            {"type": "text", "text": "<p style='margin:0'>{name_ar}</p><p><b>{expression/trend}</b>: green cover {green_then}% → {green_now}% "
                                     "(summers 2017–19 → 2024–26).<br>Average summer surface temperature {lst_avg} °C." + (" {expression/heat_rank}." if with_rank else "") + "</p>"},
            {"type": "media", "mediaInfos": [
                {"type": "linechart", "title": "Green cover (% of the hexagon)", "caption": "Share with NDVI ≥ 0.2, June–August, Sentinel-2", "value": {"fields": green_fields}},
                {"type": "linechart", "title": "Summer surface temperature (°C)", "caption": "June–August median, Landsat 8–9", "value": {"fields": lst_fields}},
            ]},
        ],
    }


def build_webmap(hexes) -> dict:
    url = hexes.layers[0].url
    layer = lambda lid, title, renderer, visible, opacity: {
        "id": lid, "title": title, "url": url, "itemId": hexes.id, "layerType": "ArcGISFeatureLayer",
        "visibility": visible, "opacity": opacity,
        "layerDefinition": {"drawingInfo": {"renderer": renderer}},
        "popupInfo": popup(),
    }
    (x0, y0), (x1, y1) = EXTENT
    return {
        # Listed bottom to top.
        "operationalLayers": [
            layer("heat", "Summer surface heat, 2017–2026", HEAT_AVERAGE, False, 0.85),
            layer("now", "Green cover now, 2024–26", GREEN_NOW, False, 1),
            layer("change", "Where Riyadh got greener, 2017–19 → 2024–26", GREEN_CHANGE, True, 1),
        ],
        "baseMap": {"title": "Dark Gray Canvas", "baseMapLayers": [
            {"id": "base", "title": "Dark Gray Base", "layerType": "ArcGISTiledMapServiceLayer",
             "url": "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer"},
            {"id": "ref", "title": "Dark Gray Reference", "layerType": "ArcGISTiledMapServiceLayer", "isReference": True,
             "url": "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer"},
        ]},
        "spatialReference": {"wkid": 102100, "latestWkid": 3857},
        "initialState": {"viewpoint": {"targetGeometry": {"xmin": x0, "ymin": y0, "xmax": x1, "ymax": y1, "spatialReference": {"wkid": 4326}}}},
        "version": "2.31", "authoringApp": "arcgis-online-portfolio", "authoringAppVersion": "1.1",
    }


def publish_map(gis, hexes):
    from arcgis.gis import ItemProperties, ItemTypeEnum

    title = TITLES["map"]
    text = json.dumps(build_webmap(hexes))
    snippet = "Ten summers of satellite imagery: where Riyadh got greener since 2017, and which neighbourhoods run hottest."
    extent = f"{EXTENT[0][0]},{EXTENT[0][1]},{EXTENT[1][0]},{EXTENT[1][1]}"
    existing = find(gis, title, "Web Map")
    if existing:
        print(f"Updating {title} …")
        existing.update(item_properties={"text": text, "snippet": snippet, "extent": extent})
        return existing
    print(f"Creating {title} …")
    props = ItemProperties(title=title, item_type=ItemTypeEnum.WEB_MAP, tags=TAGS, snippet=snippet, text=text,
                           access_information=CREDIT, description=snippet + " Layers and analysis: github.com/wadaln3ma/riyadh-green-pulse")
    item = folder(gis).add(props).result()
    item.update(item_properties={"extent": extent})
    share_public(item)
    return item


def style_layer(hexes):
    """Save the green-change style and pop-up on the layer item, so opening the layer on its own
    (outside the web map) shows the same map instead of Esri's default blue polygons."""
    hexes.update(data=json.dumps({"layers": [{"id": 0, "popupInfo": popup(with_rank=False),
                                              "layerDefinition": {"drawingInfo": {"renderer": GREEN_CHANGE}}}]}))


def run(gis):
    print("Signed in as", gis.users.me.username, "at", gis.url)
    hexes = publish_layer(gis, TITLES["hexes"], data_file("neighbourhoods.geojson"), "geojson",
                          "Central Riyadh in about 7,600 hexagons (300 m side): the share of each that is green (NDVI ≥ 0.2) "
                          "and its surface temperature for every summer from 2017 to 2026, from 33 m Sentinel-2 and Landsat imagery.")
    city = publish_layer(gis, TITLES["city"], data_file("city.csv"), "csv",
                         "City-wide summer statistics for central Riyadh, 2017–2026: green cover, NDVI, and surface temperature of green and bare ground.")
    style_layer(hexes)
    webmap = publish_map(gis, hexes)
    for it in (hexes, city, webmap):
        print(f"  {it.title}: {it.homepage}")
    for t in OLD_TITLES:
        if find(gis, t, "Feature Layer"):
            print(f"Note: the old layer '{t}' (and its source file) is no longer used by the map; you can delete both.")
    return {"hexes": hexes, "city": city, "map": webmap}


if __name__ == "__main__":
    from getpass import getpass

    from arcgis.gis import GIS

    p = argparse.ArgumentParser()
    p.add_argument("--url", default="https://ucd-cpe.maps.arcgis.com")
    p.add_argument("--user", required=True)
    a = p.parse_args()
    run(GIS(a.url, a.user, getpass(f"ArcGIS Online password for {a.user}: ")))
