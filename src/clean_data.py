from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_FOLDER = PROJECT_ROOT / "data" / "raw"
OUTPUT_FOLDER = PROJECT_ROOT / "data" / "processed"
OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

TARGET_BEATS = {
    "10H50": "University of Houston",
    "10H60": "Texas Southern University",
    "10H80": "Rice University",
}

# After removing spaces and punctuation from headers,
# map the different naming conventions to shared names.
COLUMN_ALIASES = {
    "rmsoccurrencedate": "occurrence_date",
    "occurrencedate": "occurrence_date",
    "rmsoccurrencehour": "occurrence_hour",
    "occurrencehour": "occurrence_hour",
    "streetno": "street_number",
    "streetnumber": "street_number",
    "suffix": "street_suffix",
    "streetsuffix": "street_suffix",
}

files = sorted(RAW_FOLDER.glob("crimes*.csv"))

if not files:
    raise FileNotFoundError(f"No crime CSV files found in {RAW_FOLDER}")

frames = []
summary = []

for file in files:
    # Read identifiers as text to preserve leading zeros.
    try:
        df = pd.read_csv(file, dtype="string", encoding="utf-8-sig")
    except UnicodeDecodeError:
        df = pd.read_csv(file, dtype="string", encoding="cp1252")

    original_rows = len(df)

    # Standardize column names across years.
    df.columns = (
        df.columns.str.strip()
        .str.lower()
        .str.replace(r"[^a-z0-9]", "", regex=True)
    )
    df = df.rename(columns=COLUMN_ALIASES)

    if df.columns.duplicated().any():
        raise ValueError(f"Duplicate column names in {file.name}")

    required = {"incident", "beat", "occurrence_date", "occurrence_hour"}
    missing = required - set(df.columns)

    if missing:
        raise ValueError(f"{file.name} is missing columns: {sorted(missing)}")

    # Preserve the source of each record.
    df["source_file"] = file.name
    df["source_row"] = df.index + 2

    # Trim whitespace and treat empty cells as missing.
    for column in df.select_dtypes(include="string").columns:
        df[column] = df[column].str.strip().replace("", pd.NA)

    # "Beat 10H50" -> "10H50"
    df["beat"] = (
        df["beat"]
        .str.upper()
        .str.replace(r"^BEAT\s*", "", regex=True)
        .str.strip()
    )

    df = df.loc[df["beat"].isin(TARGET_BEATS)].copy()

    # Preserve original dates and parse both observed formats.
    df["occurrence_date_raw"] = df["occurrence_date"]

    dates_us = pd.to_datetime(
        df["occurrence_date_raw"],
        format="%m/%d/%Y",
        errors="coerce",
    )
    dates_iso = pd.to_datetime(
        df["occurrence_date_raw"],
        format="%Y-%m-%d",
        errors="coerce",
    )

    df["occurrence_date"] = dates_us.fillna(dates_iso)
    df["date_needs_review"] = df["occurrence_date"].isna()

    summary.append({
        "file": file.name,
        "original_rows": original_rows,
        "selected_beat_rows": len(df),
        "dates_needing_review": int(df["date_needs_review"].sum()),
    })

    frames.append(df)

data = pd.concat(frames, ignore_index=True)

data["university_area"] = data["beat"].map(TARGET_BEATS)
data = data.sort_values(["occurrence_date", "beat"])

summary = pd.DataFrame(summary)

data.to_csv(OUTPUT_FOLDER / "hpd_selected_beats.csv", index=False)
summary.to_csv(OUTPUT_FOLDER / "cleaning_summary.csv", index=False)

print("\nCleaning summary:")
print(summary.to_string(index=False))

print("\nSelected rows by year and beat:")
print(pd.crosstab(data["occurrence_date"].dt.year, data["beat"]))

print("\nSaved files to:", OUTPUT_FOLDER)