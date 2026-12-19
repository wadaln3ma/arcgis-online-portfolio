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
    "districts": "Riyadh Green Pulse – districts",
    "city": "Riyadh Green Pulse – city by summer",
    "map": "Riyadh Green Pulse – where Riyadh got greener",
}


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


def fill(rgba, outline=(255, 255, 255, 70)):
    return {"type": "esriSFS", "style": "esriSFSSolid", "color": list(rgba),
            "outline": {"type": "esriSLS", "style": "esriSLSSolid", "color": list(outline), "width": 0.4}}


def class_breaks(field: str, breaks: list[tuple[float, float, str, tuple]]):
    return {"type": "classBreaks", "field": field, "minValue": breaks[0][0],
            "classBreakInfos": [{"classMinValue": lo, "classMaxValue": hi, "label": label, "symbol": fill(color)} for lo, hi, label, color in breaks]}


# Classes chosen from the data's real spread (see README).
GREEN_CHANGE = class_breaks("ndvi_change", [
    (-1, -0.01, "Less green than in 2017", (166, 97, 26, 200)),
    (-0.01, 0.005, "About the same", (235, 235, 228, 90)),
    (0.005, 0.015, "Slightly greener", (128, 205, 193, 170)),
    (0.015, 0.03, "Greener", (53, 151, 143, 210)),
    (0.03, 1, "Much greener", (1, 102, 94, 235)),
])
HEAT_AVERAGE = class_breaks("lst_avg", [
    (0, 50.5, "Below 50.5 °C", (255, 241, 168, 190)),
    (50.5, 51.5, "50.5 – 51.5 °C", (254, 204, 92, 200)),
    (51.5, 52.5, "51.5 – 52.5 °C", (253, 141, 60, 210)),
    (52.5, 54, "52.5 – 54 °C", (227, 26, 28, 215)),
    (54, 99, "Above 54 °C", (128, 0, 38, 225)),
])

# Arcade for the pop-ups: words a reader understands, not just field values.
ARCADE = [
    {"name": "trend", "title": "Vegetation trend", "returnType": "string", "expression": """
var c = $feature.ndvi_change;
When(c > 0.03, "Much greener than in 2017",
     c > 0.015, "Greener than in 2017",
     c > 0.005, "Slightly greener than in 2017",
     c < -0.01, "Less green than in 2017",
     "About as green as in 2017")"""},
    {"name": "heat_rank", "title": "Heat compared with the city", "returnType": "string", "expression": """
// What share of the city's districts run cooler than this one, over the ten summers?
var all = FeatureSetByName($map, "Average summer surface temperature, 2017–2026", ["lst_avg"], false);
var cooler = Count(Filter(all, "lst_avg < " + Text($feature.lst_avg, "0.00")));
"Hotter than " + Round(100 * cooler / Count(all)) + "% of the city's districts"
"""},
]


def popup(title_field: str = "name"):
    ndvi_fields = [f"ndvi_{y}" for y in YEARS]
    lst_fields = [f"lst_{y}" for y in YEARS]
    field_infos = [{"fieldName": f, "label": f"NDVI {f[-4:]}", "format": {"places": 3}} for f in ndvi_fields] + \
                  [{"fieldName": f, "label": f"{f[-4:]} °C", "format": {"places": 1}} for f in lst_fields] + \
                  [{"fieldName": "ndvi_change", "label": "NDVI change", "format": {"places": 3}},
                   {"fieldName": "lst_avg", "label": "Average surface °C", "format": {"places": 1}}]
    return {
        "title": "{" + title_field + "}",
        "expressionInfos": ARCADE,
        "fieldInfos": field_infos,
        "popupElements": [
            {"type": "text", "text": "<p style='margin:0'>{name_ar}</p><p><b>{expression/trend}</b> (NDVI {ndvi_2017} → {ndvi_2026}).<br>"
                                     "Average summer surface temperature {lst_avg} °C. {expression/heat_rank}.</p>"},
            {"type": "media", "mediaInfos": [
                {"type": "linechart", "title": "Summer vegetation (NDVI)", "caption": "June–August median, Sentinel-2", "value": {"fields": ndvi_fields}},
                {"type": "linechart", "title": "Summer surface temperature (°C)", "caption": "June–August median, Landsat 8–9", "value": {"fields": lst_fields}},
            ]},
        ],
    }


def build_webmap(districts) -> dict:
    url = districts.layers[0].url
    layer = lambda lid, title, renderer, visible: {
        "id": lid, "title": title, "url": url, "itemId": districts.id, "layerType": "ArcGISFeatureLayer",
        "visibility": visible, "opacity": 0.9,
        "layerDefinition": {"drawingInfo": {"renderer": renderer}},
        "popupInfo": popup(),
    }
    (x0, y0), (x1, y1) = EXTENT
    return {
        "operationalLayers": [
            layer("heat", "Average summer surface temperature, 2017–2026", HEAT_AVERAGE, False),
            layer("green", "Change in summer vegetation, 2017–2026", GREEN_CHANGE, True),
        ],
        "baseMap": {"title": "Light Gray Canvas", "baseMapLayers": [
            {"id": "base", "title": "Light Gray Base", "layerType": "ArcGISTiledMapServiceLayer",
             "url": "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer"},
            {"id": "ref", "title": "Light Gray Reference", "layerType": "ArcGISTiledMapServiceLayer", "isReference": True,
             "url": "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer"},
        ]},
        "spatialReference": {"wkid": 102100, "latestWkid": 3857},
        "initialState": {"viewpoint": {"targetGeometry": {"xmin": x0, "ymin": y0, "xmax": x1, "ymax": y1, "spatialReference": {"wkid": 4326}}}},
        "version": "2.31", "authoringApp": "arcgis-online-portfolio", "authoringAppVersion": "1.0",
    }


def publish_map(gis, districts):
    from arcgis.gis import ItemProperties, ItemTypeEnum

    title = TITLES["map"]
    text = json.dumps(build_webmap(districts))
    snippet = "Ten summers of satellite imagery: where Riyadh got greener since 2017, and which districts run hottest."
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


def run(gis):
    print("Signed in as", gis.users.me.username, "at", gis.url)
    districts = publish_layer(gis, TITLES["districts"], data_file("districts.geojson"), "geojson",
                              "528 districts of central Riyadh (about 1.8 km each) with summer vegetation (NDVI) and surface temperature for every summer from 2017 to 2026.")
    city = publish_layer(gis, TITLES["city"], data_file("city.csv"), "csv",
                         "City-wide summer statistics for central Riyadh, 2017–2026: green cover, NDVI, and surface temperature of green and bare ground.")
    webmap = publish_map(gis, districts)
    for it in (districts, city, webmap):
        print(f"  {it.title}: {it.homepage}")
    return {"districts": districts, "city": city, "map": webmap}


if __name__ == "__main__":
    from getpass import getpass

    from arcgis.gis import GIS

    p = argparse.ArgumentParser()
    p.add_argument("--url", default="https://ucd-cpe.maps.arcgis.com")
    p.add_argument("--user", required=True)
    a = p.parse_args()
    run(GIS(a.url, a.user, getpass(f"ArcGIS Online password for {a.user}: ")))
