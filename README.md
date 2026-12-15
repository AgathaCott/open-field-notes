# Open Field Notes

Two public reading lists, `science.json` and `craft.json`, for a small reading desk. The JSON files are served on the Pages site. They contain public titles, links, short metadata and optional image URLs. Articles and image files stay with their publishers.

Every six hours a standard GitHub Actions runner collects a bounded sample. A source may be unavailable. A release needs 60 to 78 distinct links per list from at least four source groups. An unsuccessful build leaves the last deployment in place. The scheduled job can also be started manually in Actions. GitHub may pause scheduled runs after 60 days without repository activity.

## Running

Run `python3 collect.py` with Python 3.11 or later. Output goes in `_site/`. No credentials or external packages are required. For hosting, select GitHub Actions as the Pages source on a public repository with a main branch. Only the generated site is deployed.

## Sources

Each item links to its source. Museum records come from the Art Institute of Chicago and The Metropolitan Museum of Art. Book and research metadata come from Open Library and OpenAlex. Other sources include Hacker News, Aeon, The Public Domain Review and National Day Calendar. Wikipedia metadata links to the original pages by Wikimedia contributors under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Rights to linked material remain with the respective publishers.

## Readings

Each JSON issue may include a `meters` object. Each reading has its own UTC timestamp (`at`) and `value`. Missing or outdated sources are omitted. Use the reading time when comparing snapshots. The issue generation time is separate.

- Science covers Seattle weather, [NOAA station 9447130](https://tidesandcurrents.noaa.gov/stationhome.html?id=9447130) water level in metres above MLLW and [NOAA SWPC](https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json) planetary Kp.
- Craft covers weather and waves at Camogli and Helgoland. Temperatures are in °C, sea-level pressures in hPa, winds in knots and wave heights in metres.

Weather and marine models via [Open-Meteo](https://open-meteo.com/) and MET Norway. These periodic snapshots are for reading and creative projects.
