"""
SkyPoints Data Engineering Assessment
Module: Raw member file ingestion
"""

from pathlib import Path
import pandas as pd


def load_member_file(file_path: str, source_country: str) -> pd.DataFrame:
    path = Path(file_path)

    # Check whether source file exists
    if not path.exists():
        raise FileNotFoundError(
            f"Source file not found: {path}"
        )

    # Read Excel while preserving source values
    df = pd.read_excel(
        path,
        dtype=object,
        engine="openpyxl"
    )

    # Standardize column names only
    df.columns = df.columns.astype(str).str.strip()

    # Add ingestion metadata
    df["SOURCE_COUNTRY"] = source_country
    df["SOURCE_FILE"] = path.name
    df["SOURCE_ROW_NUMBER"] = range(1, len(df) + 1)

    return df


def load_all_member_files(input_dir: str) -> pd.DataFrame:
    directory = Path(input_dir)
    country_files = {
        "AUS": "AUS.xlsx",
        "USA": "USA.xlsx",
        "IND": "IND.xlsx"
    }

    dataframes = []

    for country, filename in country_files.items():
        file_path = directory / filename
        country_df = load_member_file(
            file_path,
            country
        )
        dataframes.append(country_df)

    combined_df = pd.concat(
        dataframes,
        ignore_index=True,
        sort=False
    )

    return combined_df
