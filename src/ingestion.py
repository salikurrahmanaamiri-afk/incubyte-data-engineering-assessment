"""
SkyPoints Data Engineering Assessment
Module: Raw member file ingestion

Responsibilities:
1. Read country-specific Excel files.
2. Preserve original source columns.
3. Add ingestion metadata.
4. Combine records without normalizing business fields.
"""

from pathlib import Path

import pandas as pd


def load_member_file(file_path: str, source_country: str) -> pd.DataFrame:
 """
 Load one country-specific Excel file.

 Args:
 file_path: Path to the Excel file.
 source_country: Country code (AUS, USA, IND).

 Returns:
 DataFrame containing original source columns
 and ingestion metadata.
 """

 path = Path(file_path)

 if not path.exists():
 raise FileNotFoundError(f"Source file not found: {path}")

 df = pd.read_excel(
 path,
 dtype=object,
 engine="openpyxl"
 )

 # Remove accidental leading/trailing spaces
 # from column names only.
 df.columns = df.columns.astype(str).str.strip()

 # Add technical metadata without modifying
 # original business values.
 df["SOURCE_COUNTRY"] = source_country
 df["SOURCE_FILE"] = path.name
 df["SOURCE_ROW_NUMBER"] = range(1, len(df) + 1)

 return df


def load_all_member_files(input_dir: str) -> pd.DataFrame:
 """
 Load all three country files and combine them.

 Expected filenames:
 AUS.xlsx
 USA.xlsx
 IND.xlsx
 """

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
 file_path=file_path,
 source_country=country
 )

 dataframes.append(country_df)

 combined_df = pd.concat(
 dataframes,
 ignore_index=True,
 sort=False
 )

 return combined_df
