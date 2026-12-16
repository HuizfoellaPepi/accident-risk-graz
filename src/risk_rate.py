"""Compute the accident risk rate per weather condition, season and time of day.

Reads data/clean/accidents.csv and data/clean/weather_hours.csv and writes
data/clean/risk_by_condition.csv with one row per weather x season x time of
day (48 rows):

    accidents            number of accidents with injuries in that condition
    hours                weather hours of that condition (GeoSphere, 16412)
    risk_per_1000_hours  accidents per 1,000 weather hours, empty if too few hours
    risk_label           text for the map: the rate, or "not enough data"

Team decision in GitHub issue 6 (option A): conditions with fewer than
50 weather hours show "not enough data" instead of a rate. The accident
count is still shown. This also avoids a division by zero for the
conditions with 0 hours.

There is no exact date per accident, so accidents and weather hours are
matched by weather, season and time of day only (see CLAUDE.md).

Run from the project root:
    python src/risk_rate.py
"""

from pathlib import Path

import pandas as pd

# Paths, relative to the project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ACCIDENTS_FILE = PROJECT_ROOT / "data" / "clean" / "accidents.csv"
WEATHER_FILE = PROJECT_ROOT / "data" / "clean" / "weather_hours.csv"
CLEAN_FILE = PROJECT_ROOT / "data" / "clean" / "risk_by_condition.csv"

# Known numbers (see CLAUDE.md)
EXPECTED_TOTAL_ACCIDENTS = 21480
EXPECTED_TOTAL_HOURS = 91857
EXPECTED_ROWS = 48  # 3 weather conditions x 4 seasons x 4 times of day

# Team decision, GitHub issue 6: below this many hours there is no rate
MIN_HOURS = 50
NOT_ENOUGH_DATA = "not enough data"

# The columns that describe one condition
CONDITION_COLUMNS = ["weather", "season", "time_of_day"]


def count_accidents(accidents):
    """Sum the accidents per condition (over all 80 m cells and severities)."""
    return accidents.groupby(CONDITION_COLUMNS, as_index=False)["accidents"].sum()


def join_hours(accident_counts, weather):
    """Put accidents and weather hours side by side, one row per condition.

    Starts from the weather table, so a condition without accidents gets 0.
    Stops with an error if an accident condition has no weather row,
    because those accidents would be lost silently.
    """
    unmatched = accident_counts.merge(
        weather[CONDITION_COLUMNS], on=CONDITION_COLUMNS, how="left", indicator=True
    )
    unmatched = unmatched[unmatched["_merge"] == "left_only"]
    if not unmatched.empty:
        raise ValueError(
            f"{len(unmatched)} accident conditions have no weather hours row"
        )

    table = weather.merge(accident_counts, on=CONDITION_COLUMNS, how="left")
    table["accidents"] = table["accidents"].fillna(0).astype(int)
    return table[CONDITION_COLUMNS + ["accidents", "hours"]]


def add_risk_rate(table, min_hours=MIN_HOURS):
    """Add the rate per 1,000 hours and the label shown on the map.

    Works on any table with the columns "accidents" and "hours".
    Rows with fewer than min_hours hours get no rate (empty) and the
    label "not enough data"; their accident count stays as it is.
    """
    table = table.copy()
    enough_hours = table["hours"] >= min_hours

    # Only divide where there are enough hours, so we never divide by 0
    table["risk_per_1000_hours"] = float("nan")
    table.loc[enough_hours, "risk_per_1000_hours"] = (
        table.loc[enough_hours, "accidents"] / table.loc[enough_hours, "hours"] * 1000
    ).round(2)

    table["risk_label"] = NOT_ENOUGH_DATA
    table.loc[enough_hours, "risk_label"] = table.loc[
        enough_hours, "risk_per_1000_hours"
    ].map(lambda rate: f"{rate:.2f}")
    return table


def check_risk(risk, min_hours=MIN_HOURS):
    """Stop with an error if the table does not match the known facts."""
    if len(risk) != EXPECTED_ROWS:
        raise ValueError(f"Found {len(risk)} rows, expected {EXPECTED_ROWS}")

    total_accidents = int(risk["accidents"].sum())
    if total_accidents != EXPECTED_TOTAL_ACCIDENTS:
        raise ValueError(
            f"Sum of accidents is {total_accidents}, "
            f"expected {EXPECTED_TOTAL_ACCIDENTS}"
        )

    total_hours = int(risk["hours"].sum())
    if total_hours != EXPECTED_TOTAL_HOURS:
        raise ValueError(
            f"Sum of hours is {total_hours}, expected {EXPECTED_TOTAL_HOURS}"
        )

    # Rows with too few hours must have no rate, all others must have one
    too_few = risk["hours"] < min_hours
    if risk.loc[too_few, "risk_per_1000_hours"].notna().any():
        raise ValueError(f"A rate is shown for a condition with < {min_hours} hours")
    if risk.loc[~too_few, "risk_per_1000_hours"].isna().any():
        raise ValueError(f"A rate is missing for a condition with >= {min_hours} hours")
    if (risk.loc[too_few, "risk_label"] != NOT_ENOUGH_DATA).any():
        raise ValueError(f'A condition with < {min_hours} hours is not "{NOT_ENOUGH_DATA}"')

    # No infinite rates (would mean a division by zero slipped through)
    rates = risk["risk_per_1000_hours"].dropna()
    if (rates == float("inf")).any() or (rates < 0).any():
        raise ValueError("Found an infinite or negative rate")


def build_risk_table(accidents_file=ACCIDENTS_FILE, weather_file=WEATHER_FILE):
    """Read the two clean CSVs and return the checked risk table."""
    accidents = pd.read_csv(accidents_file)
    weather = pd.read_csv(weather_file)
    table = join_hours(count_accidents(accidents), weather)
    risk = add_risk_rate(table)
    check_risk(risk)
    return risk


def main(
    accidents_file=ACCIDENTS_FILE, weather_file=WEATHER_FILE, clean_file=CLEAN_FILE
):
    """Build, check and write the risk table."""
    risk = build_risk_table(accidents_file, weather_file)

    clean_file = Path(clean_file)
    clean_file.parent.mkdir(parents=True, exist_ok=True)
    risk.to_csv(clean_file, index=False)

    too_few = risk[risk["risk_label"] == NOT_ENOUGH_DATA]
    print(
        f"Wrote {len(risk)} rows to {clean_file}; "
        f"{len(too_few)} conditions with < {MIN_HOURS} hours "
        f"({too_few['accidents'].sum()} accidents) show '{NOT_ENOUGH_DATA}'"
    )


if __name__ == "__main__":
    main()
