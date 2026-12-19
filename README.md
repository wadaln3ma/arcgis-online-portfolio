# ArcGIS Online portfolio

Web maps, dashboards and StoryMaps built in ArcGIS Online, kept **as code**: the data, the publishing
scripts, the map definitions and the dashboard and story definitions all live in this repo. Any of them
can be rebuilt in another ArcGIS Online account by running a script.

## Riyadh Green Pulse

The ArcGIS Online edition of [Riyadh Green Pulse](https://github.com/wadaln3ma/riyadh-green-pulse):
ten summers of Sentinel-2 and Landsat imagery showing where Riyadh got greener since 2017 and which
districts run hottest.

| | |
|---|---|
| **Web map** | *Riyadh Green Pulse – where Riyadh got greener* (link added after publishing) |
| **Dashboard** | built from [docs/dashboard.md](green-pulse/docs/dashboard.md) |
| **StoryMap** | built from [docs/storymap.md](green-pulse/docs/storymap.md) |

### What's in it

- **`data/districts.geojson`**: 528 cells of about 1.8 km, each with summer NDVI and surface temperature
  for every year from 2017 to 2026, the change since 2017, and ten-year averages
- **`data/city.csv`**: one row per summer: green cover, mean NDVI, surface temperature of green and bare ground
- **`publish.py`**: publishes both as hosted layers and builds the web map: class-break renderers, pop-ups
  with Arcade (plain-language trend, the district's heat rank across the city) and yearly line charts.
  Re-running it updates the same items, so the dashboard and story never break.
- **`backup.py`**: saves the web map, dashboard and StoryMap definitions into `items/`
- **`build_data.py`**: rebuilds the data from the Green Pulse results

### Two choices worth explaining

- **Vegetation is mapped as change, heat as a ten-year average.** Mapping heat change from 2017 would
  mislead: summer 2017 was unusually hot, so almost every district would look like it cooled. The ten-year
  average shows the real pattern of hot and cool districts.
- **Colour classes come from the data's spread.** Most districts changed by under ±0.01 NDVI, so that band
  is "about the same", and the classes above it separate the 10% of districts that really changed.

### Run it

In ArcGIS Online: **App launcher → Notebook → New notebook → Standard**, upload `green-pulse/publish.ipynb`,
and run the cells. No password is needed inside ArcGIS Online.

Or on your own computer:

```bash
pip install arcgis
python green-pulse/publish.py --user YOUR_USERNAME          # asks for your password
```

## Licence

Code: MIT. Data: derived from Copernicus Sentinel-2 (ESA) and Landsat 8–9 (USGS/NASA) imagery, and
OpenStreetMap (ODbL) names.
