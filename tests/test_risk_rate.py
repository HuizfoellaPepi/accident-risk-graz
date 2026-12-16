"""Tests for src/risk_rate.py (GitHub issue 6, team decision: option A)."""

import sys
from pathlib import Path

import pandas as pd
import pytest

# Make src/ importable
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

import risk_rate as rr  # noqa: E402

EXPECTED_COLUMNS = [
    "weather",
    "season",
    "time_of_day",
    "accidents",
    "hours",
    "risk_per_1000_hours",
    "risk_label",
]

# The five conditions with 0 weather hours and their accidents (issue 6)
ZERO_HOUR_ACCIDENTS = {
    ("Snow/ice/other", "Summer", "Morning 6-10"): 1,
    ("Snow/ice/other", "Summer", "Day 10-16"): 6,
    ("Snow/ice/other", "Summer", "Evening 16-22"): 7,
    ("Snow/ice/other", "Summer", "Night 22-6"): 0,
    ("Snow/ice/other", "Autumn", "Evening 16-22"): 16,
}


@pytest.fixture(scope="module")
def risk(tmp_path_factory):
    """Run the step once, write the CSV to a temp folder and read it back."""
    out_file = tmp_path_factory.mktemp("clean") / "risk_by_condition.csv"
    rr.main(clean_file=out_file)
    return pd.read_csv(out_file)


def row(risk, weather, season, time_of_day):
    """Return the one row of a condition."""
    match = risk[
        (risk["weather"] == weather)
        & (risk["season"] == season)
        & (risk["time_of_day"] == time_of_day)
    ]
    assert len(match) == 1
    return match.iloc[0]


def test_columns(risk):
    assert list(risk.columns) == EXPECTED_COLUMNS


def test_exactly_48_rows(risk):
    assert len(risk) == 48


def test_total_accidents_is_21480(risk):
    """No accident is lost when joining with the weather hours."""
    assert risk["accidents"].sum() == 21480


def test_total_hours_is_91857(risk):
    assert risk["hours"].sum() == 91857


def test_zero_hour_conditions_show_not_enough_data(risk):
    """The five 0-hour conditions get no rate but keep their accidents."""
    for (weather, season, time_of_day), accidents in ZERO_HOUR_ACCIDENTS.items():
        r = row(risk, weather, season, time_of_day)
        assert r["hours"] == 0
        assert r["accidents"] == accidents
        assert pd.isna(r["risk_per_1000_hours"])
        assert r["risk_label"] == "not enough data"


def test_zero_hour_conditions_have_30_accidents(risk):
    zero_hours = risk[risk["hours"] == 0]
    assert len(zero_hours) == 5
    assert zero_hours["accidents"].sum() == 30


def test_all_conditions_below_50_hours_show_not_enough_data(risk):
    below = risk[risk["hours"] < 50]
    assert below["risk_per_1000_hours"].isna().all()
    assert (below["risk_label"] == "not enough data").all()


def test_all_conditions_with_50_hours_or_more_have_a_rate(risk):
    enough = risk[risk["hours"] >= 50]
    assert enough["risk_per_1000_hours"].notna().all()
    assert (enough["risk_label"] != "not enough data").all()


def test_no_infinite_rates(risk):
    rates = risk["risk_per_1000_hours"].dropna()
    assert (rates != float("inf")).all()
    assert (rates >= 0).all()


def test_rate_is_accidents_per_1000_hours(risk):
    """Recompute one rate by hand: No precipitation, Winter, Night."""
    r = row(risk, "No precipitation", "Winter", "Night 22-6")
    expected = round(r["accidents"] / r["hours"] * 1000, 2)
    assert r["risk_per_1000_hours"] == pytest.approx(expected)
    assert r["risk_label"] == f"{expected:.2f}"


# Small made-up tables to test the rule at the edge of 50 hours


def test_49_hours_is_not_enough_and_50_hours_is_enough():
    table = pd.DataFrame({"accidents": [3, 3, 3], "hours": [0, 49, 50]})
    result = rr.add_risk_rate(table)
    assert list(result["risk_label"]) == ["not enough data", "not enough data", "60.00"]
    assert result["risk_per_1000_hours"].isna().tolist() == [True, True, False]
    # The accident count is still shown for every row
    assert list(result["accidents"]) == [3, 3, 3]


# The checks below make sure the built-in checks stop the run on broken data.


def test_join_fails_on_accident_condition_without_hours():
    counts = pd.DataFrame(
        [{"weather": "Fog", "season": "Winter", "time_of_day": "Night 22-6", "accidents": 2}]
    )
    weather = pd.DataFrame(
        [{"weather": "Rain", "season": "Winter", "time_of_day": "Night 22-6", "hours": 10}]
    )
    with pytest.raises(ValueError, match="no weather hours row"):
        rr.join_hours(counts, weather)


def test_check_fails_if_rate_shown_below_50_hours(risk):
    broken = risk.copy()
    zero = broken.index[broken["hours"] == 0][0]
    broken.loc[zero, "risk_per_1000_hours"] = 1.0
    with pytest.raises(ValueError, match="< 50 hours"):
        rr.check_risk(broken)


def test_check_fails_on_wrong_total_accidents(risk):
    broken = risk.copy()
    broken.loc[0, "accidents"] -= 1
    with pytest.raises(ValueError, match="expected 21480"):
        rr.check_risk(broken)


def test_check_fails_on_wrong_total_hours(risk):
    broken = risk.copy()
    broken.loc[0, "hours"] -= 1
    with pytest.raises(ValueError, match="expected 91857"):
        rr.check_risk(broken)
