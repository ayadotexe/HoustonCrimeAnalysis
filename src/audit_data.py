from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FILE = PROJECT_ROOT / "processed" / "hpd_selected_beats.csv"

df = pd.read_csv(FILE, dtype="string")
dates = pd.to_datetime(
    df["occurrence_date"],
    format="%Y-%m-%d",
    errors="coerce",
)

# 1. Check actual date coverage within the selected beats.
coverage = (
    df.assign(parsed_date=dates)
    .groupby("source_file")
    .agg(
        rows=("incident", "size"),
        first_date=("parsed_date", "min"),
        last_date=("parsed_date", "max"),
    )
)

print("\nDATE COVERAGE")
print(coverage.to_string())

# 2. Count missing values in the original data fields.
source_columns = [
    column for column in df.columns
    if column not in {
        "source_file",
        "source_row",
        "university_area",
        "occurrence_date_raw",
        "date_needs_review",
    }
]

missing = df[source_columns].isna().sum().sort_values(ascending=False)

print("\nMISSING VALUES")
print(missing.to_string())

# 3. Inspect hours and offense counts.
for column in ["occurrence_hour", "offensecount"]:
    values = pd.to_numeric(df[column], errors="coerce")

    if column == "occurrence_hour":
        valid = values.between(0, 23) & values.mod(1).eq(0)
    else:
        valid = values.ge(0) & values.mod(1).eq(0)

    invalid = df[column].notna() & ~valid.fillna(False)

    print(f"\n{column.upper()} VALUES")
    print(df[column].value_counts(dropna=False).to_string())
    print("Invalid nonmissing values:", int(invalid.sum()))

# 4. Flag identical records, ignoring source and derived fields.
duplicates = df.duplicated(subset=source_columns, keep=False)

print("\nPOSSIBLE DUPLICATES")
print("Rows belonging to identical-record groups:", int(duplicates.sum()))
print(
    "Extra identical rows beyond the first:",
    int(df.duplicated(subset=source_columns).sum()),
)

# 5. Inspect coordinate ranges.
coordinates = df[["maplongitude", "maplatitude"]].apply(
    pd.to_numeric,
    errors="coerce",
)

print("\nCOORDINATE SUMMARY")
print(coordinates.describe().to_string())

invalid_coordinates = (
    (
        df["maplongitude"].notna()
        & ~coordinates["maplongitude"].between(-180, 180)
    )
    | (
        df["maplatitude"].notna()
        & ~coordinates["maplatitude"].between(-90, 90)
    )
).fillna(False)

print(
    "Rows with invalid nonmissing coordinates:",
    int(invalid_coordinates.sum()),
)