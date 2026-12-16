"""Tests for src/load_weather.py (GitHub issue 2)."""

import hashlib
import sys
from pathlib import Path

import pandas as pd
import pytest

# Make src/ importable
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

import load_weather as lw  # noqa: E402

EXPECTED_COLUMNS = ["weather", "season", "time_of_day", "hours"]


def file_hash(path):
    """SHA-256 of a file, to see whether it changed."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def clean_csv(tmp_path_factory):
    """Run the loader once, write the CSV to a temp folder and read it back."""
    raw_hash_before = file_hash(lw.RAW_FILE)
    out_file = tmp_path_factory.mktemp("clean") / "weather_hours.csv"
    lw.main(clean_file=out_file)
    raw_hash_after = file_hash(lw.RAW_FILE)
    return pd.read_csv(out_file), raw_hash_before, raw_hash_after


@pytest.fixture(scope="module")
def sheet_total():
    """The number in the Total row of the raw sheet."""
    _, total = lw.load_weather()
    return total


def test_columns(clean_csv):
    weather, _, _ = clean_csv
    assert list(weather.columns) == EXPECTED_COLUMNS


def test_exactly_48_rows(clean_csv):
    weather, _, _ = clean_csv
    assert len(weather) == 48


def test_total_row_is_skipped(clean_csv):
    weather, _, _ = clean_csv
    assert "Total" not in set(weather["weather"])


def test_total_hours_is_91857(clean_csv):
    weather, _, _ = clean_csv
    assert weather["hours"].sum() == 91857


def test_total_equals_total_row_in_sheet(clean_csv, sheet_total):
    weather, _, _ = clean_csv
    assert sheet_total == 91857
    assert weather["hours"].sum() == sheet_total


def test_no_missing_values(clean_csv):
    weather, _, _ = clean_csv
    assert weather.notna().all().all()


def test_no_negative_hours(clean_csv):
    weather, _, _ = clean_csv
    assert (weather["hours"] >= 0).all()


def test_every_combination_once(clean_csv):
    """Each weather x season x time of day appears exactly once (3 x 4 x 4)."""
    weather, _, _ = clean_csv
    counts = weather.groupby(["weather", "season", "time_of_day"]).size()
    assert len(counts) == 48
    assert (counts == 1).all()
    assert set(weather["weather"]) == set(lw.WEATHER_VALUES)
    assert set(weather["season"]) == set(lw.SEASON_VALUES)
    assert set(weather["time_of_day"]) == set(lw.TIME_OF_DAY_VALUES)


def test_raw_file_unchanged(clean_csv):
    _, raw_hash_before, raw_hash_after = clean_csv
    assert raw_hash_before == raw_hash_after


# The checks below make sure the built-in check stops the run on broken data.


def test_check_fails_on_wrong_total(clean_csv, sheet_total):
    weather, _, _ = clean_csv
    broken = weather.copy()
    broken.loc[0, "hours"] -= 1
    with pytest.raises(ValueError, match="expected 91857"):
        lw.check_weather(broken, sheet_total)


def test_check_fails_if_total_row_differs(clean_csv):
    weather, _, _ = clean_csv
    with pytest.raises(ValueError, match="Total row says 91000"):
        lw.check_weather(weather, 91000)


def test_check_fails_on_missing_row(clean_csv, sheet_total):
    weather, _, _ = clean_csv
    broken = weather.iloc[1:].reset_index(drop=True)
    with pytest.raises(ValueError, match="expected 48"):
        lw.check_weather(broken, sheet_total)


def test_check_fails_on_negative_hours(clean_csv, sheet_total):
    weather, _, _ = clean_csv
    broken = weather.copy()
    broken.loc[0, "hours"] = -5
    with pytest.raises(ValueError, match="negative hours"):
        lw.check_weather(broken, sheet_total)


def test_check_fails_on_missing_hours(clean_csv, sheet_total):
    weather, _, _ = clean_csv
    broken = weather.copy()
    broken["hours"] = broken["hours"].astype(float)
    broken.loc[0, "hours"] = None
    with pytest.raises(ValueError, match="missing values"):
        lw.check_weather(broken, sheet_total)


def test_check_fails_on_duplicate_combination(clean_csv, sheet_total):
    weather, _, _ = clean_csv
    broken = weather.copy()
    broken.loc[1, ["weather", "season", "time_of_day"]] = broken.loc[
        0, ["weather", "season", "time_of_day"]
    ].values
    with pytest.raises(ValueError, match="duplicate"):
        lw.check_weather(broken, sheet_total)


def test_total_row_would_be_caught_if_not_skipped(clean_csv, sheet_total):
    """If the Total row slipped into the data, the check must stop the run."""
    weather, _, _ = clean_csv
    total_row = pd.DataFrame(
        [{"weather": "Total", "season": None, "time_of_day": None, "hours": 91857}]
    )
    broken = pd.concat([weather, total_row], ignore_index=True)
    with pytest.raises(ValueError):
        lw.check_weather(broken, sheet_total)
