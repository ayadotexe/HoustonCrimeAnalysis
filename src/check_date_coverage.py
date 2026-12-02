from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_FOLDER = PROJECT_ROOT / "raw"
OUTPUT_FOLDER = PROJECT_ROOT / "processed"
OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

summaries = []
missing_dates = []

for file in sorted(RAW_FOLDER.glob("crimes*.csv")):
    year = int(file.stem.replace("crimes", ""))

    try:
        df = pd.read_csv(file, dtype="string", encoding="utf-8-sig")
    except UnicodeDecodeError:
        df = pd.read_csv(file, dtype="string", encoding="cp1252")

    df.columns = (
        df.columns.str.strip()
        .str.lower()
        .str.replace(r"[^a-z0-9]", "", regex=True)
    )

    date_column = (
        "rmsoccurrencedate"
        if "rmsoccurrencedate" in df.columns
        else "occurrencedate"
    )

    raw_dates = df[date_column].str.strip()

    dates = pd.to_datetime(
        raw_dates, format="%m/%d/%Y", errors="coerce"
    ).fillna(
        pd.to_datetime(
            raw_dates, format="%Y-%m-%d", errors="coerce"
        )
    )

    observed = pd.DatetimeIndex(dates.dropna().unique()).sort_values()
    expected = pd.date_range(f"{year}-01-01", f"{year}-12-31")
    missing = expected.difference(observed)

    # Dates absent between the first and last observed dates.
    # These deserve closer inspection than dates after a partial-year cutoff.
    within_year = observed[observed.year == year]

    if len(within_year):
        internal_missing = pd.date_range(
            within_year.min(), within_year.max()
        ).difference(within_year)
    else:
        internal_missing = pd.DatetimeIndex([])

    summaries.append({
        "file": file.name,
        "expected_days_full_year": len(expected),
        "observed_days_in_year": len(within_year),
        "first_observed_date": within_year.min(),
        "last_observed_date": within_year.max(),
        "absent_days_full_year": len(missing),
        "absent_days_within_observed_span": len(internal_missing),
        "missing_or_invalid_date_rows": int(dates.isna().sum()),
        "rows_outside_file_year": int(
            (dates.notna() & dates.dt.year.ne(year)).sum()
        ),
    })

    for date in missing:
        missing_dates.append({
            "file": file.name,
            "date": date,
            "within_observed_span": date in internal_missing,
        })

summary = pd.DataFrame(summaries)
summary.to_csv(OUTPUT_FOLDER / "date_coverage_summary.csv", index=False)

pd.DataFrame(
    missing_dates,
    columns=["file", "date", "within_observed_span"],
).to_csv(
    OUTPUT_FOLDER / "dates_without_citywide_records.csv",
    index=False,
)

print(summary.to_string(index=False))