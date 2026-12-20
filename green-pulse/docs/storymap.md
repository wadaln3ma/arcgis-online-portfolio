# Build the StoryMap

About 45 minutes in ArcGIS StoryMaps. The text below is a draft: change it into your own words.
Make the dashboard first, because the last section embeds it.

**ArcGIS Online → App launcher → ArcGIS StoryMaps → New story → Start from scratch.**
Design: theme **Obsidian** (dark) or **Summit** (light); cover style **Full**.

---

## Cover

- **Title:** Is Riyadh getting greener?
- **Subtitle:** Ten summers of satellite imagery, 2017–2026
- **Byline:** Abdulrahman Hamad, surveying engineer
- **Image:** a screenshot of the vegetation change map, or a Sentinel-2 true-colour view of Riyadh

## 1. The question

> Riyadh is planting on a huge scale. Can you see it from space yet?
>
> In a Riyadh summer, nothing green survives without irrigation. Desert shrubs dry out, so anything
> still green in June, July and August is watered: parks, street trees, gardens and farms. That makes
> summer the fairest season to measure the city's planted green.

## 2. How green is measured

Add a **sidecar** (docked) with the web map on the side.

- *Slide 1, "Vegetation from space":* plants reflect much more near-infrared light than red. NDVI, the
  normalised difference of the two, is close to 0 for sand and concrete and rises above 0.2 for healthy
  irrigated plants. Map: the vegetation change layer.
- *Slide 2, "Clouds and a hidden trap":* each summer uses the 12 clearest Sentinel-2 days, with clouds
  masked pixel by pixel. Since January 2022, Sentinel-2 adds 1,000 to every value it stores; left in,
  it would make vegetation seem to collapse that year. The pipeline removes it.
- *Slide 3, "Fair comparisons":* only pixels seen clearly in all ten summers are counted, so a cloudy year
  can't look like lost green.

## 3. The finding

**Big number block:** `2.3% → 3.7%`, caption *green cover in central Riyadh, summer 2017 to summer 2026*.

> That is about 60% more green ground in nine years. Most of the gain sits in new parks and planted
> areas in the north and centre, while the Wadi Hanifa valley in the west carried most of the green
> in 2017.

Add the **express map** or the web map zoomed to the neighbourhood that greened most.

## 4. Why it matters: heat

**Swipe block:** left *Change in summer vegetation*, right *Average summer surface temperature*
(both in the web map; set the swipe to use layers of one map).

> In every one of the ten summers, green ground was cooler than bare ground, by about 2 °C at the
> surface. The city's average swings with each year's weather, so the steady signal is the gap.

Add an **image** of the dashboard's "green vs bare" chart, or embed the chart from the dashboard.

## 5. Explore it yourself

**Embed block:** the dashboard (Share → copy the link → Embed).
Then one paragraph and two buttons:
- **Button:** *Before-and-after map* → https://wadaln3ma.github.io/riyadh-green-pulse/
- **Button:** *Code and data* → https://github.com/wadaln3ma/riyadh-green-pulse

## 6. Limits (keep it honest)

> A 30 m pixel mixes trees, roads and roofs, so new street trees show as a modest rise. Construction,
> new paving and dust also move the numbers. Land surface temperature is the ground at about 10:30 in
> the morning, not the air temperature.

## Credits

Copernicus Sentinel-2 (ESA); Landsat 8–9 (USGS/NASA); Microsoft Planetary Computer; neighbourhood names
© OpenStreetMap contributors. Analysis and story: Abdulrahman Hamad.

**Publish → Everyone.** Then run `backup.py` so the story's definition is saved in this repo too.
