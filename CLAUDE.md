# Accident Risk Graz

Interactive risk map of road accidents in Graz for the city's traffic planners.
Autonomy level: Swarmia 3 (task agent). A second team member reviews every change.

## Workflow
1. Work only on the given issue, on a new branch named issue-<number>.
2. Every data step checks a known number (21,480 accidents, 91,857 weather hours).
3. Write a test in tests/ for each check (pytest).
4. Open a pull request: what you changed, which tests ran, what you could not check.
5. Ask before adding a new package.

## You may not
- change anything in data/raw/
- push to main or merge your own pull request
- use passwords, tokens or API keys

## Data facts
- Input for now: data/raw/Accident_Risk_Graz_Data.xlsx (prepared by the team).
- Accidents: Statistics Austria, accidents with injuries, Graz, 2013-2025 (CC BY 4.0),
  already grouped into 80 m cells.
- Weather: GeoSphere Austria, hourly, station Graz Universitaet 16412 (CC BY 4.0).
- No exact date per accident: match weather by season and time of day only.
- No traffic volume.

## Style
- Python, simple code with comments in English.