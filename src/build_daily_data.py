from pathlib import Path

import pandas as pd
import holidays

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FOLDER = PROJECT_ROOT / "data" / "processed"

START_DATE = "2021-01-01"
END_DATE = "2026-06-30"

BEATS = {
    "10H50": "University of Houston",
    "10H60": "Texas Southern University",
    "10H80": "Rice University",
}

df = pd.read_csv(
    DATA_FOLDER / "hpd_selected_beats.csv",
    dtype={"incident": "string", "beat": "string"},
    parse_dates=["occurrence_date"],
)

# Stop if a record cannot be assigned to a day or incident.
if df[["incident", "occurrence_date", "beat"]].isna().any().any():
    raise ValueError("Missing incident, date, or beat. Review before aggregation.")

if not df["beat"].isin(BEATS).all():
    raise ValueError("Unexpected beat found.")

if not df["occurrence_date"].between(START_DATE, END_DATE).all():
    raise ValueError("Dates outside the intended coverage period.")

# One incident can contain multiple offense rows.
# Count each incident once within its date and beat.
counts = (
    df.groupby(["occurrence_date", "beat"])["incident"]
    .nunique()
)

# Include every covered day for every selected beat.
calendar = pd.MultiIndex.from_product(
    [
        pd.date_range(START_DATE, END_DATE),
        list(BEATS),
    ],
    names=["date", "beat"],
)

# Match the group index names to the complete calendar.
counts.index = counts.index.set_names(["date", "beat"])

daily = (
    counts.reindex(calendar, fill_value=0)
    .rename("incident_count")
    .reset_index()
)

daily["university_area"] = daily["beat"].map(BEATS)
daily["weekend"] = daily["date"].dt.dayofweek.ge(5).astype(int)

# Flag actual and observed U.S. federal holidays.
us_holidays = holidays.US(
    years=range(2021, 2027),
    observed=True,
)

daily["holiday_name"] = daily["date"].dt.date.map(
    lambda date: us_holidays.get(date)
)

daily["holiday"] = daily["holiday_name"].notna().astype(int)

# Read and validate the home-game reference data.
games = pd.read_csv(
    PROJECT_ROOT / "data" / "reference" / "home_games.csv",
    dtype="string",
)

required = ["date", "beat", "opponent", "venue", "source_url"]

if not set(required).issubset(games.columns):
    raise ValueError("Home-game CSV is missing required columns.")

for column in required:
    games[column] = games[column].str.strip()

if games[required].isna().any().any() or games[required].eq("").any().any():
    raise ValueError("Home-game CSV contains missing values.")

games["date"] = pd.to_datetime(
    games["date"], format="%Y-%m-%d", errors="raise"
)

if not games["beat"].isin(BEATS).all():
    raise ValueError("Unexpected beat in home-game CSV.")

if not games["date"].between(START_DATE, END_DATE).all():
    raise ValueError("Home-game dates outside dataset coverage.")

if games.duplicated(["date", "beat"]).any():
    raise ValueError("Duplicate date-and-beat combinations in home-game CSV.")

# Check the collected game totals by year and beat.
expected_games = pd.DataFrame(
    {
        "10H50": [5, 6, 7, 6, 6],
        "10H60": [5, 4, 5, 5, 6],
        "10H80": [6, 6, 7, 6, 7],
    },
    index=[2021, 2022, 2023, 2024, 2025],
)

actual_games = pd.crosstab(games["date"].dt.year, games["beat"])
actual_games = actual_games.reindex(
    index=expected_games.index,
    columns=expected_games.columns,
    fill_value=0,
)

if not actual_games.eq(expected_games).all().all():
    raise ValueError("Game totals do not match the collected schedules.")

# Match by BOTH date and beat.
daily = daily.merge(
    games[["date", "beat"]].assign(game_day=1),
    on=["date", "beat"],
    how="left",
    validate="one_to_one",
)

daily["game_day"] = daily["game_day"].fillna(0).astype(int)

assert daily["game_day"].sum() == len(games)

# Check that aggregation preserves the intended incident count.
expected_total = df.drop_duplicates(
    subset=["occurrence_date", "beat", "incident"]
).shape[0]

assert daily["incident_count"].sum() == expected_total
assert len(daily) == 6021
assert not daily.duplicated(["date", "beat"]).any()

daily.to_csv(DATA_FOLDER / "hpd_daily.csv", index=False)

print("Daily observations:", len(daily))
print("Total incident counts across daily beat observations:", expected_total)
print("Zero-count observations:", daily["incident_count"].eq(0).sum())

print("\nDays per year and beat:")
print(pd.crosstab(daily["date"].dt.year, daily["beat"]))

print("\nFirst rows:")
print(daily.head(9).to_string(index=False))

print("\nHoliday dates:")
print(
    daily.loc[daily["holiday"].eq(1), ["date", "holiday_name"]]
    .drop_duplicates()
    .head(20)
    .to_string(index=False)
)

print("\nHome-game days by year and beat:")
print(
    daily.pivot_table(
        index=daily["date"].dt.year,
        columns="beat",
        values="game_day",
        aggfunc="sum",
        fill_value=0,
    )
)

print("\nTotal home-game observations:", daily["game_day"].sum())