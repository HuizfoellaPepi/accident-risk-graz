"""Tests for src/load_accidents.py (GitHub issue 1)."""

import hashlib
import sys
from pathlib import Path

import pandas as pd
import pytest

# Make src/ importable
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

import load_accidents as la  # noqa: E402

EXPECTED_COLUMNS = [
    "cell_id",
    "latitude",
    "longitude",
    "weather",
    "season",
    "time_of_day",
    "severity",
    "accidents",
]


def file_hash(path):
    """SHA-256 of a file, to see whether it changed."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def clean_csv(tmp_path_factory):
    """Run the loader once, write the CSV to a temp folder and read it back."""
    raw_hash_before = file_hash(la.RAW_FILE)
    out_file = tmp_path_factory.mktemp("clean") / "accidents.csv"
    la.main(clean_file=out_file)
    raw_hash_after = file_hash(la.RAW_FILE)
    return pd.read_csv(out_file), raw_hash_before, raw_hash_after


def test_columns(clean_csv):
    accidents, _, _ = clean_csv
    assert list(accidents.columns) == EXPECTED_COLUMNS


def test_total_accidents_is_21480(clean_csv):
    accidents, _, _ = clean_csv
    assert accidents["accidents"].sum() == 21480


def test_no_missing_coordinates(clean_csv):
    accidents, _, _ = clean_csv
    assert accidents["latitude"].notna().all()
    assert accidents["longitude"].notna().all()


def test_all_points_inside_graz(clean_csv):
    accidents, _, _ = clean_csv
    outside = accidents[~la.inside_graz(accidents)]
    assert outside.empty, f"{len(outside)} points outside Graz"


def test_raw_file_unchanged(clean_csv):
    _, raw_hash_before, raw_hash_after = clean_csv
    assert raw_hash_before == raw_hash_after


def test_check_fails_on_wrong_total(clean_csv):
    """The built-in check must stop the run if one accident is missing."""
    accidents, _, _ = clean_csv
    broken = accidents.copy()
    broken.loc[0, "accidents"] -= 1
    with pytest.raises(ValueError, match="expected 21480"):
        la.check_accidents(broken)


def test_check_fails_on_point_outside_graz(clean_csv):
    """The built-in check must stop the run for a point outside Graz (Vienna)."""
    accidents, _, _ = clean_csv
    broken = accidents.copy()
    broken.loc[0, ["latitude", "longitude"]] = [48.2082, 16.3738]
    with pytest.raises(ValueError, match="outside the Graz city area"):
        la.check_accidents(broken)


def test_check_fails_on_missing_coordinate(clean_csv):
    accidents, _, _ = clean_csv
    broken = accidents.copy()
    broken.loc[0, "latitude"] = None
    with pytest.raises(ValueError, match="missing coordinates"):
        la.check_accidents(broken)
