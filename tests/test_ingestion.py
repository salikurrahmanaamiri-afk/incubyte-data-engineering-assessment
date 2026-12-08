import pandas as pd

from src.ingestion import load_member_file, load_all_member_files


def test_load_member_file(tmp_path):
    """Test loading one country Excel file."""

    source_file = tmp_path / "AUS.xlsx"

    pd.DataFrame({
        "Unique ID": [1, 2],
        "Member Name": ["Mike", "John"],
        "Tier Type": ["PLT", "GLD"]
    }).to_excel(source_file, index=False)

    result = load_member_file(
        str(source_file),
        "AUS"
    )

    assert len(result) == 2
    assert result["SOURCE_COUNTRY"].unique().tolist() == ["AUS"]
    assert result["SOURCE_FILE"].iloc[0] == "AUS.xlsx"
    assert result["SOURCE_ROW_NUMBER"].tolist() == [1, 2]


def test_load_all_member_files(tmp_path):
    """Test combining three country files."""

    country_data = {
        "AUS": "Mike",
        "USA": "Sam",
        "IND": "Vikas"
    }

    for country, name in country_data.items():

        pd.DataFrame({
            "Member Name": [name],
            "ID": [1]
        }).to_excel(
            tmp_path / f"{country}.xlsx",
            index=False
        )

    result = load_all_member_files(str(tmp_path))

    assert len(result) == 3

    assert set(result["SOURCE_COUNTRY"]) == {
        "AUS", "USA", "IND"
    }
