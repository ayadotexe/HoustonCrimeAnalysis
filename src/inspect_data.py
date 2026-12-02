from pathlib import Path

import pandas as pd


# Locate the project folder regardless of where the script runs.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_FOLDER = PROJECT_ROOT / "raw"

csv_files = sorted(RAW_FOLDER.glob("*.csv"))

if not csv_files:
    raise FileNotFoundError(f"No CSV files found in {RAW_FOLDER}")

print(f"Found {len(csv_files)} CSV files.")

for file in csv_files:
    print(f"\nFILE: {file.name}")

    try:
        sample = pd.read_csv(
            file,
            nrows=5,
            dtype="string",
            encoding="utf-8-sig",
        )
    except UnicodeDecodeError:
        print("UTF-8 decoding failed. Retrying with Windows-1252.")
        sample = pd.read_csv(
            file,
            nrows=5,
            dtype="string",
            encoding="cp1252",
        )

    print("\nColumns:")
    print(sample.columns.tolist())

    print("\nFirst 5 rows:")
    print(sample.to_string(index=False))