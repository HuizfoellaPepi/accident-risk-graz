"""Draw a first interactive heatmap of the accidents in Graz.

Reads data/clean/accidents.csv (one row per 80 m cell, condition and
severity) and writes output/accident_map.html, a single HTML file that can
be opened in a browser.

The accidents are added up per 80 m cell: each cell becomes one heatmap
point with its number of accidents as weight. The weights of all cells
add up to the known 21,480 accidents.

No new Python package is used (team decision for issue 8): the HTML file
loads the JavaScript map library Leaflet and its heatmap plugin
Leaflet.heat from a CDN. The browser needs internet for these scripts and
for the background map.

The background map is basemap.at (Austria's official basemap, CC BY 4.0).
OpenStreetMap's own tile server blocks maps opened as a local file
(403 "Access blocked"), basemap.at does not.

Run from the project root:
    python src/accident_map.py
"""

import json
from pathlib import Path

import pandas as pd

# Paths, relative to the project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ACCIDENTS_FILE = PROJECT_ROOT / "data" / "clean" / "accidents.csv"
MAP_FILE = PROJECT_ROOT / "output" / "accident_map.html"

# Known number: accidents with injuries in Graz, 2013-2025 (see CLAUDE.md)
EXPECTED_TOTAL_ACCIDENTS = 21480

# Start view of the map: Graz city centre (Hauptplatz)
CENTER_LAT, CENTER_LON = 47.0707, 15.4395
START_ZOOM = 13

# Heatmap look (review of PR 9).
# Leaflet.heat divides every weight by 2 for each zoom level below its
# "maxZoom" option. Without that option it uses the map's maxZoom (19), so
# at the start zoom 13 every weight was divided by 64 and nothing turned red.
# With HEAT_MAX_ZOOM = START_ZOOM the weights count in full at the start view.
# A spot turns red at about HEAT_MAX accidents (busiest 80 m cell: 73).
HEAT_MAX = 60
HEAT_MAX_ZOOM = START_ZOOM
HEAT_RADIUS = 12  # pixels
HEAT_BLUR = 15  # pixels

# Background map: basemap.at, grey version (tile order z/y/x)
TILE_URL = (
    "https://mapsneu.wien.gv.at/basemap/bmapgrau/normal/google3857/"
    "{z}/{y}/{x}.png"
)
TILE_ATTRIBUTION = (
    'Background map: <a href="https://basemap.at">basemap.at</a> (CC BY 4.0) | '
    "Accidents: Statistics Austria (CC BY 4.0)"
)

# Pinned versions of the JavaScript libraries (loaded by the browser)
LEAFLET_CSS = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"
LEAFLET_JS = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"
LEAFLET_HEAT_JS = "https://unpkg.com/leaflet.heat@0.2.0/dist/leaflet-heat.js"


def accidents_per_cell(accidents):
    """Add up the accidents per 80 m cell, one row per cell.

    Each cell has exactly one coordinate (its centre), so we can group by
    cell_id and keep that coordinate.
    """
    cells = accidents.groupby("cell_id", as_index=False).agg(
        latitude=("latitude", "first"),
        longitude=("longitude", "first"),
        accidents=("accidents", "sum"),
    )
    return cells


def check_cells(cells):
    """Stop with an error if the heatmap points do not match the known facts."""
    total = int(cells["accidents"].sum())
    if total != EXPECTED_TOTAL_ACCIDENTS:
        raise ValueError(
            f"Heatmap uses {total} accidents, expected {EXPECTED_TOTAL_ACCIDENTS}"
        )

    missing = cells[["latitude", "longitude"]].isna().any(axis=1).sum()
    if missing > 0:
        raise ValueError(f"{missing} cells have missing coordinates")

    if (cells["accidents"] <= 0).any():
        raise ValueError("Found a cell with 0 or fewer accidents")


def heat_points(cells):
    """Turn the cell table into a list of [latitude, longitude, accidents]."""
    return [
        [round(float(row.latitude), 6), round(float(row.longitude), 6), int(row.accidents)]
        for row in cells.itertuples()
    ]


def build_html(points):
    """Return the full HTML page for the heatmap.

    The points are stored as JSON in a <script id="accident-data"> block,
    so the page (and the test) can read them back.
    """
    total = sum(point[2] for point in points)
    points_json = json.dumps(points, separators=(",", ":"))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Accidents with injuries in Graz, 2013-2025</title>
<link rel="stylesheet" href="{LEAFLET_CSS}">
<style>
  html, body {{ height: 100%; margin: 0; }}
  #map {{ height: 100%; }}
  .info {{
    background: white; padding: 8px 12px; border-radius: 4px;
    box-shadow: 0 1px 4px rgba(0, 0, 0, 0.3);
    font: 14px/1.4 Arial, sans-serif; max-width: 280px;
  }}
  .info h1 {{ font-size: 16px; margin: 0 0 4px; }}
</style>
</head>
<body>
<div id="map"></div>

<!-- Heatmap points: [latitude, longitude, accidents] per 80 m cell -->
<script id="accident-data" type="application/json">{points_json}</script>

<script src="{LEAFLET_JS}"></script>
<script src="{LEAFLET_HEAT_JS}"></script>
<script>
  // Without internet the map scripts cannot load: say so instead of a blank page
  if (typeof L === "undefined" || typeof L.heatLayer === "undefined") {{
    document.getElementById("map").innerHTML =
      "<p style='font: 16px Arial, sans-serif; padding: 20px'>" +
      "The map could not load. It needs internet for the map library " +
      "(Leaflet) and the background map (basemap.at).</p>";
    throw new Error("Leaflet or Leaflet.heat not loaded");
  }}

  // Background map: basemap.at (works when the file is opened locally)
  var map = L.map("map").setView([{CENTER_LAT}, {CENTER_LON}], {START_ZOOM});
  L.tileLayer({json.dumps(TILE_URL)}, {{
    maxZoom: 19,
    attribution: {json.dumps(TILE_ATTRIBUTION)}
  }}).addTo(map);

  // Heatmap: one point per 80 m cell, weighted by its number of accidents.
  // maxZoom: weights count in full from this zoom on (see HEAT_MAX_ZOOM).
  var points = JSON.parse(document.getElementById("accident-data").textContent);
  L.heatLayer(points, {{
    max: {HEAT_MAX}, maxZoom: {HEAT_MAX_ZOOM},
    radius: {HEAT_RADIUS}, blur: {HEAT_BLUR}
  }}).addTo(map);

  // Info box in the top right corner
  var info = L.control({{position: "topright"}});
  info.onAdd = function () {{
    var div = L.DomUtil.create("div", "info");
    div.innerHTML =
      "<h1>Accidents with injuries in Graz</h1>" +
      "2013-2025, {total:,} accidents in {len(points):,} cells of 80 m.<br>" +
      "Red = many accidents. No traffic volume, so this is not yet a risk rate.";
    return div;
  }};
  info.addTo(map);
</script>
</body>
</html>
"""


def main(accidents_file=ACCIDENTS_FILE, map_file=MAP_FILE):
    """Read, check and write the heatmap HTML file."""
    accidents = pd.read_csv(accidents_file)
    cells = accidents_per_cell(accidents)
    check_cells(cells)

    map_file = Path(map_file)
    map_file.parent.mkdir(parents=True, exist_ok=True)
    map_file.write_text(build_html(heat_points(cells)), encoding="utf-8")
    print(
        f"Wrote heatmap with {len(cells)} cells "
        f"({cells['accidents'].sum()} accidents) to {map_file}"
    )


if __name__ == "__main__":
    main()
