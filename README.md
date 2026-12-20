# ArcGIS Online portfolio

Web maps, dashboards and StoryMaps built in ArcGIS Online, kept **as code**: the data, the publishing
scripts, the map definitions and the dashboard and story definitions all live in this repo. Any of them
can be rebuilt in another ArcGIS Online account by running a script.

## Riyadh Green Pulse

The ArcGIS Online edition of [Riyadh Green Pulse](https://github.com/wadaln3ma/riyadh-green-pulse):
ten summers of Sentinel-2 and Landsat imagery showing where Riyadh got greener since 2017 and which
neighbourhoods run hottest.

| | |
|---|---|
| **Web map** | *Riyadh Green Pulse – where Riyadh got greener* (link added after publishing) |
| **Dashboard** | built from [docs/dashboard.md](green-pulse/docs/dashboard.md) |
| **StoryMap** | built from [docs/storymap.md](green-pulse/docs/storymap.md) |

### What's in it

- **`data/neighbourhoods.geojson`**: about 7,600 hexagons (300 m side). Each has the share that is green
  (NDVI ≥ 0.2) and the surface temperature for every summer from 2017 to 2026, measured from the
  full-resolution 33 m imagery rather than coarse averages
- **`data/city.csv`**: one row per summer: green cover, mean NDVI, surface temperature of green and bare ground
- **`publish.py`**: publishes both as hosted layers and builds the web map: class-break renderers, pop-ups
  with Arcade (plain-language trend, the neighbourhood's heat rank across the city) and yearly line charts.
  Re-running it updates the same items, so the dashboard and story never break.
- **`backup.py`**: saves the web map, dashboard and StoryMap definitions into `items/`
- **`build_data.py`**: rebuilds the data from the Green Pulse results

### Choices worth explaining

- **Small hexagons, not big squares.** Riyadh's green is narrow: street trees, a park, a wadi. Averaged
  over 1.8 km squares it disappears into the desert. At 300 m, the Wadi Hanifa belt and the new parks
  stand out. Hexagons don't line up into rows, so they read as places rather than as a grid.
- **Green cover, not average NDVI.** "18% of this neighbourhood is green" means something to a reader;
  "NDVI rose by 0.012" doesn't. A pixel counts as green at NDVI ≥ 0.2, the pipeline's threshold, and the
  hexagons add up to the official city figures to within 0.02 percentage points.
- **Three summers at each end.** The trend compares 2017–19 with 2024–26, so one unusual summer can't fake it.
- **"About the same" is not drawn.** Only real change (±2 points or more) is coloured, on a dark base map,
  so the eye goes straight to where the city changed.
- **Heat as a ten-year average.** Summer 2017 was unusually hot, so mapping heat change from 2017 would make
  almost everywhere look cooler. The average shows which neighbourhoods run hot, year after year.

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
