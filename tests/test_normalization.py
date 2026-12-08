import pandas as pd

from src.normalization import (
    normalize_member_data,
    parse_date
)


def test_usa_date_parsing():
    """Verify USA numeric date format."""

    result = parse_date("6152022", "USA")

    assert result.isoformat() == "2022-06-15"


def test_invalid_date_returns_none():
    """Verify invalid dates are not silently corrected."""

    result = parse_date("2021-13-13", "AUS")

    assert result is None


def test_missing_optional_dob_is_accepted():
    """DOB is optional according to the assessment."""

    df = pd.DataFrame([{
        "SOURCE_COUNTRY": "AUS",
        "SOURCE_FILE": "AUS.xlsx",
        "SOURCE_ROW_NUMBER": 1,
        "Unique ID": 1,
        "Member Name": "Mike",
        "Tier Type": "PLT",
        "Date of Birth": None,
        "Date of Enrollment": pd.Timestamp("2022-05-11"),
        "Date of Flight": pd.Timestamp("2022-08-01")
    }])

    valid, rejected = normalize_member_data(
        df,
        batch_id="TEST_001"
    )

    assert len(valid) == 1
    assert len(rejected) == 0
    assert pd.isna(valid.iloc[0]["DOB"])


def test_invalid_enrollment_is_rejected():
    """Mandatory enrollment date must be valid."""

    df = pd.DataFrame([{
        "SOURCE_COUNTRY": "AUS",
        "SOURCE_FILE": "AUS.xlsx",
        "SOURCE_ROW_NUMBER": 2,
        "Unique ID": 2,
        "Member Name": "Jonnathan",
        "Tier Type": "GLD",
        "Date of Birth": pd.Timestamp("1997-12-13"),
        "Date of Enrollment": "2021-13-13",
        "Date of Flight": pd.Timestamp("2022-01-05")
    }])

    valid, rejected = normalize_member_data(
        df,
        batch_id="TEST_002"
    )

    assert len(valid) == 0
    assert len(rejected) == 1

    assert (
        rejected.iloc[0]["ERROR_CODE"]
        == "INVALID_ENROLLMENT_DATE"
    )

    assert rejected.iloc[0]["BATCH_ID"] == "TEST_002"
    assert rejected.iloc[0]["SOURCE_ROW_NUMBER"] == 2
