"""Load the weather hours for Graz and write a clean CSV.

Reads the sheet "Weather_Hours" from data/raw/Accident_Risk_Graz_Data.xlsx
(GeoSphere Austria, station Graz Universitaet 16412) and writes
data/clean/weather_hours.csv with one row per weather condition x season x
time of day (48 rows). Below the data the sheet has an empty row and a
"Total" row; both are skipped, and the Total is used as a check.
The raw file is only read, never changed.

Run from the project root:
    python src/load_weather.py
"""

from pathlib import Path

import pandas as pd

# Paths, relative to the project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_FILE = PROJECT_ROOT / "data" / "raw" / "Accident_Risk_Graz_Data.xlsx"
CLEAN_FILE = PROJECT_ROOT / "data" / "clean" / "weather_hours.csv"
SHEET_NAME = "Weather_Hours"

# Known numbers (see CLAUDE.md and GitHub issue 2)
EXPECTED_TOTAL_HOURS = 91857
EXPECTED_ROWS = 48  # 3 weather conditions x 4 seasons x 4 times of day

# Allowed values, the same labels as in data/clean/accidents.csv
WEATHER_VALUES = ["No precipitation", "Rain", "Snow/ice/other"]
SEASON_VALUES = ["Winter", "Spring", "Summer", "Autumn"]
TIME_OF_DAY_VALUES = ["Night 22-6", "Morning 6-10", "Day 10-16", "Evening 16-22"]

# Column names in the Excel sheet -> column names in the clean CSV
COLUMN_NAMES = {
    "Weather": "weather",
    "Season": "season",
    "Time_of_day": "time_of_day",
    "Hours": "hours",
}


def read_sheet(raw_file=RAW_FILE):
    """Read the Weather_Hours sheet as it is, with the clean column names."""
    raw = pd.read_excel(raw_file, sheet_name=SHEET_NAME)
    sheet = raw[list(COLUMN_NAMES)].rename(columns=COLUMN_NAMES)

    # Remove stray spaces in the text columns (empty cells stay empty)
    for column in ["weather", "season", "time_of_day"]:
        sheet[column] = sheet[column].str.strip()

    return sheet


def split_data_and_total(sheet):
    """Split the sheet into the data rows and the number in the Total row.

    Data rows are rows that have a season and a time of day.
    The empty row and the Total row have neither, so they are dropped.
    """
    total_rows = sheet[sheet["weather"] == "Total"]
    if len(total_rows) != 1:
        raise ValueError(f"Expected 1 Total row, found {len(total_rows)}")
    sheet_total = int(total_rows["hours"].iloc[0])

    is_data = sheet["season"].notna() & sheet["time_of_day"].notna()
    weather = sheet[is_data].reset_index(drop=True)
    return weather, sheet_total


def load_weather(raw_file=RAW_FILE):
    """Return the 48 data rows and the Total from the sheet."""
    sheet = read_sheet(raw_file)
    weather, sheet_total = split_data_and_total(sheet)
    return weather, sheet_total


def check_weather(weather, sheet_total):
    """Stop with an error if the table does not match the known facts."""
    if len(weather) != EXPECTED_ROWS:
        raise ValueError(f"Found {len(weather)} rows, expected {EXPECTED_ROWS}")

    missing = weather.isna().any(axis=1).sum()
    if missing > 0:
        raise ValueError(f"{missing} rows have missing values")

    negative = (weather["hours"] < 0).sum()
    if negative > 0:
        raise ValueError(f"{negative} rows have negative hours")

    # Each row must use a known label, and each combination must appear once
    allowed = {
        "weather": WEATHER_VALUES,
        "season": SEASON_VALUES,
        "time_of_day": TIME_OF_DAY_VALUES,
    }
    for column, values in allowed.items():
        unknown = set(weather[column]) - set(values)
        if unknown:
            raise ValueError(f"Unknown {column} values: {sorted(unknown)}")

    duplicates = weather.duplicated(["weather", "season", "time_of_day"]).sum()
    if duplicates > 0:
        raise ValueError(f"{duplicates} duplicate weather/season/time rows")

    total = int(weather["hours"].sum())
    if total != EXPECTED_TOTAL_HOURS:
        raise ValueError(f"Sum of hours is {total}, expected {EXPECTED_TOTAL_HOURS}")
    if total != sheet_total:
        raise ValueError(
            f"Sum of hours is {total}, but the Total row says {sheet_total}"
        )


def main(raw_file=RAW_FILE, clean_file=CLEAN_FILE):
    """Load, check and write the clean CSV."""
    weather, sheet_total = load_weather(raw_file)
    check_weather(weather, sheet_total)

    weather["hours"] = weather["hours"].astype(int)
    clean_file = Path(clean_file)
    clean_file.parent.mkdir(parents=True, exist_ok=True)
    weather.to_csv(clean_file, index=False)
    print(
        f"Wrote {len(weather)} rows "
        f"({weather['hours'].sum()} hours) to {clean_file}"
    )


if __name__ == "__main__":
    main()
