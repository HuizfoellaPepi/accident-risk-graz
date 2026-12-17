"""Tests for src/accident_map.py (GitHub issue 8)."""

import json
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

# Make src/ importable
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

import accident_map as am  # noqa: E402
import load_accidents as la  # noqa: E402


def read_points(html):
    """Read the heatmap points back from the <script id="accident-data"> block."""
    match = re.search(
        r'<script id="accident-data" type="application/json">(.*?)</script>',
        html,
        re.DOTALL,
    )
    assert match, "No accident-data block in the HTML"
    return json.loads(match.group(1))


@pytest.fixture(scope="module")
def map_file(tmp_path_factory):
    """Run the step once and write the map to a temp folder."""
    out_file = tmp_path_factory.mktemp("output") / "accident_map.html"
    am.main(map_file=out_file)
    return out_file


@pytest.fixture(scope="module")
def html(map_file):
    return map_file.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def points(html):
    return read_points(html)


def test_map_file_is_created(map_file):
    assert map_file.exists()
    assert map_file.stat().st_size > 0


def test_default_path_is_output_accident_map_html():
    assert am.MAP_FILE == PROJECT_ROOT / "output" / "accident_map.html"


def test_html_is_a_heatmap_page(html):
    assert html.startswith("<!DOCTYPE html>")
    assert "L.heatLayer(" in html
    assert am.LEAFLET_JS in html
    assert am.LEAFLET_HEAT_JS in html


def test_all_21480_accidents_are_used(points):
    """The weights of all heatmap points add up to the known number."""
    assert sum(point[2] for point in points) == 21480


def test_one_point_per_cell(points):
    accidents = pd.read_csv(am.ACCIDENTS_FILE)
    assert len(points) == accidents["cell_id"].nunique() == 4321


def test_points_are_inside_graz(points):
    cells = pd.DataFrame(points, columns=["latitude", "longitude", "accidents"])
    assert la.inside_graz(cells).all()


def test_every_point_has_at_least_one_accident(points):
    assert all(point[2] >= 1 for point in points)


def test_busiest_cell_has_73_accidents(points):
    """Recompute the busiest cell from the clean CSV and compare."""
    accidents = pd.read_csv(am.ACCIDENTS_FILE)
    busiest = accidents.groupby("cell_id")["accidents"].sum().max()
    assert busiest == 73
    assert max(point[2] for point in points) == busiest


def test_info_box_shows_the_numbers(html):
    assert "21,480 accidents in 4,321 cells" in html


# Review of PR 9: colours, background map and the 277 at Jakominiplatz


def test_heatmap_has_max_and_max_zoom(html):
    """Without maxZoom, Leaflet.heat divides weights by 64 at zoom 13 (all pale)."""
    assert "max: 60, maxZoom: 13" in html
    assert am.HEAT_MAX_ZOOM == am.START_ZOOM


def test_top_cells_reach_full_colour(points):
    """The busiest cells reach HEAT_MAX on their own, so they show red."""
    weights = sorted((point[2] for point in points), reverse=True)
    assert sum(w >= am.HEAT_MAX for w in weights) == 8


def test_background_map_is_basemap_at(html):
    """OpenStreetMap tiles are blocked (403) when the file is opened locally."""
    assert "tile.openstreetmap.org" not in html
    assert "mapsneu.wien.gv.at/basemap/bmapgrau" in html
    assert "basemap.at</a> (CC BY 4.0)" in html
    assert "Statistics Austria (CC BY 4.0)" in html


def test_jakominiplatz_277_is_a_3x3_window_not_one_cell():
    """The 277 in the Hotspots sheet = 3x3 cells (~240 m) around cell 18222."""
    raw = pd.read_excel(la.RAW_FILE, sheet_name="Accidents")
    per_cell = raw.groupby(["Row", "Col"])["Accidents"].sum()
    centre = raw.loc[raw["Cell_ID"] == 18222, ["Row", "Col"]].iloc[0]
    window = per_cell.loc[
        (per_cell.index.get_level_values("Row").isin(range(centre.Row - 1, centre.Row + 2)))
        & (per_cell.index.get_level_values("Col").isin(range(centre.Col - 1, centre.Col + 2)))
    ]
    assert window.sum() == 277
    assert window.max() == 67  # the busiest single 80 m cell in that window

    hotspots = pd.read_excel(la.RAW_FILE, sheet_name="Hotspots")
    first = hotspots.iloc[0]
    assert first["Hotspot"] == "Jakominiplatz / Jakoministraße"
    assert first["Accidents (~120 m)"] == 277


# The checks below make sure the built-in check stops the run on broken data.


def test_check_fails_on_missing_accident():
    accidents = pd.read_csv(am.ACCIDENTS_FILE)
    cells = am.accidents_per_cell(accidents)
    cells.loc[0, "accidents"] -= 1
    with pytest.raises(ValueError, match="expected 21480"):
        am.check_cells(cells)


def test_check_fails_on_missing_coordinate():
    accidents = pd.read_csv(am.ACCIDENTS_FILE)
    cells = am.accidents_per_cell(accidents)
    cells.loc[0, "latitude"] = None
    with pytest.raises(ValueError, match="missing coordinates"):
        am.check_cells(cells)


def test_dropped_rows_are_noticed(tmp_path):
    """If rows are lost in the CSV, no map file is written."""
    accidents = pd.read_csv(am.ACCIDENTS_FILE)
    short_csv = tmp_path / "accidents.csv"
    accidents.iloc[1:].to_csv(short_csv, index=False)
    out_file = tmp_path / "accident_map.html"
    with pytest.raises(ValueError, match="expected 21480"):
        am.main(accidents_file=short_csv, map_file=out_file)
    assert not out_file.exists()
