# Build the dashboard

About 30 minutes in ArcGIS Dashboards. Run `publish.ipynb` first: the dashboard uses its three items.

**Goal:** one screen that answers *"Is Riyadh getting greener, and does it matter?"* A map, three numbers,
two charts and a ranked list.

## 1. Create it

ArcGIS Online → **App launcher → Dashboards → Create dashboard**.
Title: `Riyadh Green Pulse`, tags `Riyadh, NDVI, Sentinel-2, urban heat`, folder **Riyadh Green Pulse**.
**Theme:** dark (Settings → Theme → Dark). Satellite stories read well on dark.

## 2. Map

**Add element → Map →** *Riyadh Green Pulse – where Riyadh got greener*.
- Map tools: turn on **Layer visibility**, **Legend** and **Default extent**.
- Pop-ups stay on: they already have the trend text and both yearly charts.

## 3. Three numbers (indicators)

Make each indicator use a **data expression** (Arcade), so the numbers come from the data, not typed in.
In the indicator: **Select a layer → New data expression**, paste, replace `CITY_ITEM_ID` with the ID of
*Riyadh Green Pulse – city by summer* (it's in the item page's URL), **Test**, **Done**.

```js
// Green cover now, then and growth: one row the indicators can read.
var city = FeatureSetByPortalItem(Portal("https://ucd-cpe.maps.arcgis.com"), "CITY_ITEM_ID", 0,
                                  ["year", "green_cover_pct", "cooling_c"], false);
var first = First(OrderBy(city, "year ASC"));
var last  = First(OrderBy(city, "year DESC"));
var cooling = Mean(city, "cooling_c");
return FeatureSet({
  fields: [
    { name: "now",     type: "esriFieldTypeDouble" },
    { name: "before",  type: "esriFieldTypeDouble" },
    { name: "growth",  type: "esriFieldTypeDouble" },
    { name: "cooling", type: "esriFieldTypeDouble" },
    { name: "years",   type: "esriFieldTypeString" }
  ],
  geometryType: "",
  features: [{ attributes: {
    now: last.green_cover_pct, before: first.green_cover_pct,
    growth: 100 * (last.green_cover_pct / first.green_cover_pct - 1),
    cooling: cooling, years: Text(first.year) + "–" + Text(last.year)
  }}]
});
```

| Indicator | Value | Format | Label (top / bottom) |
|---|---|---|---|
| Green cover | Statistic, **Max** of `now` | 1 decimal, suffix `%` | `Green cover` / `of central Riyadh, summer {years}` |
| Growth | Statistic, **Max** of `growth` | 0 decimals, prefix `+`, suffix `%` | `More green ground` / `since 2017` |
| Cooling | Statistic, **Max** of `cooling` | 1 decimal, suffix ` °C` | `Green ground runs cooler` / `than bare ground, average summer` |

Colour the first two green (`#35978F`) and the third orange (`#FD8D3C`).

## 4. Two charts

**Green cover by summer** — **Add element → Serial chart →** *city by summer*.
- Category field `year`, statistic **none** (show values), value field `green_cover_pct`.
- Series: columns, colour `#35978F`. Axis title `% of the city`.

**Green ground vs bare ground** — another serial chart on the same table.
- Category `year`; **Split by: Fields** → add `lst_bare` (label *Bare ground*, `#E31A1C`) and `lst_green`
  (label *Green ground*, `#35978F`). Series type: **line**, markers on.
- Value axis: turn off *zero* so the gap is visible. Axis title `°C at the surface`.

## 5. Ranked list

**Add element → List →** *Riyadh Green Pulse – neighbourhoods*.
- Filter: `named` **equals** `1` (hexagons inside a named neighbourhood).
- Sort by `green_change` **descending**, maximum 10 features.
- Line item template:
  ```
  <b>{name}</b> <span style="color:#74c476">+{green_change} points green</span><br>
  <small>{name_ar} · {green_then}% → {green_now}% · average {lst_avg} °C</small>
  ```
- **Actions → Selection changed → Map → Zoom** and **Flash**. Picking one now flies the map there.

## 6. Layout and share

Put the header and the three indicators across the top, the map left (about 60% wide), the list right,
and the two charts under the map. **Save**, then **Share → Everyone**.

Then run `backup.py` from a notebook: the dashboard's definition is saved into this repo, so it can be
rebuilt in any account.
