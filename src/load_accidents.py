"""Load the accident data for Graz and write a clean CSV.

Reads the sheet "Accidents" from data/raw/Accident_Risk_Graz_Data.xlsx
(one row per 80 m cell and condition) and writes data/clean/accidents.csv.
The raw file is only read, never changed.

Run from the project root:
    python src/load_accidents.py
"""

from pathlib import Path

import pandas as pd

# Paths, relative to the project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_FILE = PROJECT_ROOT / "data" / "raw" / "Accident_Risk_Graz_Data.xlsx"
CLEAN_FILE = PROJECT_ROOT / "data" / "clean" / "accidents.csv"
SHEET_NAME = "Accidents"

# Known number: accidents with injuries in Graz, 2013-2025 (see CLAUDE.md)
EXPECTED_TOTAL_ACCIDENTS = 21480

# Rough bounding box of the Graz city area (WGS84 degrees).
# This is a box around the city limits, not the exact city border.
GRAZ_LAT_MIN, GRAZ_LAT_MAX = 46.99, 47.14
GRAZ_LON_MIN, GRAZ_LON_MAX = 15.33, 15.54

# Column names in the Excel sheet -> column names in the clean CSV
COLUMN_NAMES = {
    "Cell_ID": "cell_id",
    "Latitude": "latitude",
    "Longitude": "longitude",
    "Weather": "weather",
    "Season": "season",
    "Time_of_day": "time_of_day",
    "Severity": "severity",
    "Accidents": "accidents",
}


def load_accidents(raw_file=RAW_FILE):
    """Read the Accidents sheet and return a table with the clean column names."""
    raw = pd.read_excel(raw_file, sheet_name=SHEET_NAME)

    # Keep only the columns we need (drops the grid helpers Row and Col)
    accidents = raw[list(COLUMN_NAMES)].rename(columns=COLUMN_NAMES)

    # Remove stray spaces in the text columns
    for column in ["weather", "season", "time_of_day", "severity"]:
        accidents[column] = accidents[column].str.strip()

    return accidents


def inside_graz(accidents):
    """Return True/False per row: is the point inside the Graz bounding box?"""
    return (
        accidents["latitude"].between(GRAZ_LAT_MIN, GRAZ_LAT_MAX)
        & accidents["longitude"].between(GRAZ_LON_MIN, GRAZ_LON_MAX)
    )


def check_accidents(accidents):
    """Stop with an error if the table does not match the known facts."""
    total = int(accidents["accidents"].sum())
    if total != EXPECTED_TOTAL_ACCIDENTS:
        raise ValueError(
            f"Sum of accidents is {total}, expected {EXPECTED_TOTAL_ACCIDENTS}"
        )

    missing = accidents[["latitude", "longitude"]].isna().any(axis=1).sum()
    if missing > 0:
        raise ValueError(f"{missing} rows have missing coordinates")

    outside = (~inside_graz(accidents)).sum()
    if outside > 0:
        raise ValueError(f"{outside} rows lie outside the Graz city area")


def main(raw_file=RAW_FILE, clean_file=CLEAN_FILE):
    """Load, check and write the clean CSV."""
    accidents = load_accidents(raw_file)
    check_accidents(accidents)

    clean_file = Path(clean_file)
    clean_file.parent.mkdir(parents=True, exist_ok=True)
    accidents.to_csv(clean_file, index=False)
    print(
        f"Wrote {len(accidents)} rows "
        f"({accidents['accidents'].sum()} accidents) to {clean_file}"
    )


if __name__ == "__main__":
    main()
