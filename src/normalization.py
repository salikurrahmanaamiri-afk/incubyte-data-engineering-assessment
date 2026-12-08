"""
SkyPoints Data Engineering Assessment
Module: Country schema normalization

Responsibilities:
1. Map country-specific schemas to a canonical schema.
2. Parse country-specific date formats.
3. Validate mandatory fields.
4. Separate valid and rejected records.
5. Preserve rejection details for auditing and reprocessing.
"""

from datetime import datetime
from uuid import uuid4
import re

import pandas as pd


COLUMN_MAPPINGS = {
    "AUS": {
        "SOURCE_MEMBER_ID": "Unique ID",
        "MEMBER_NAME": "Member Name",
        "TIER_CODE": "Tier Type",
        "DOB": "Date of Birth",
        "ENROLLMENT_DATE": "Date of Enrollment",
        "FLIGHT_DATE": "Date of Flight",
    },
    "USA": {
        "SOURCE_MEMBER_ID": "ID",
        "MEMBER_NAME": "Name",
        "TIER_CODE": "TierCode",
        "DOB": "DOB",
        "ENROLLMENT_DATE": "EnrollmentDate",
        "FLIGHT_DATE": "FlightDate",
    },
    "IND": {
        "SOURCE_MEMBER_ID": "ID",
        "MEMBER_NAME": "Name",
        "TIER_CODE": "TierCode",
        "DOB": "DOB",
        "ENROLLMENT_DATE": "EnrollmentDate",
        "FLIGHT_DATE": "Flight Date",
        "MEMBER_TYPE": "Individual or Corporate",
    },
}


def is_missing(value):
    """Safely check whether a source value is missing."""
    if value is None:
        return True

    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def parse_date(value, country):
    """Parse dates using the source-country-specific format."""

    if is_missing(value):
        return None

    if isinstance(value, (pd.Timestamp, datetime)):
        return value.date()

    if country == "USA":
        digits = re.sub(r"\D", "", str(value))

        if len(digits) not in (7, 8):
            return None

        try:
            return datetime.strptime(digits, "%m%d%Y").date()
        except ValueError:
            return None

    try:
        parsed = pd.to_datetime(value, errors="coerce")

        if pd.isna(parsed):
            return None

        return parsed.date()

    except (ValueError, TypeError):
        return None


def normalize_member_data(df, batch_id=None):
    """
    Normalize country-specific member records.

    Args:
        df: Combined raw member DataFrame.
        batch_id: Identifier supplied by the ingestion process.
            A new identifier is generated if not supplied.

    Returns:
        valid_df: Canonical valid member records.
        rejected_df: Records with structured rejection details.
    """

    if batch_id is None:
        batch_id = str(uuid4())

    valid_records = []
    rejected_records = []
    seen_source_member_keys = set()

    for _, row in df.iterrows():

        country = row.get("SOURCE_COUNTRY")
        source_file = row.get("SOURCE_FILE")
        source_row_number = row.get("SOURCE_ROW_NUMBER")

        # Preserve the original record for audit purposes.
        raw_record = row.to_dict()

        if country not in COLUMN_MAPPINGS:
            rejected_records.append({
                "SOURCE_COUNTRY": country,
                "SOURCE_FILE": source_file,
                "SOURCE_ROW_NUMBER": source_row_number,
                "RAW_RECORD": raw_record,
                "ERROR_CODE": "UNSUPPORTED_COUNTRY",
                "REJECTION_REASON": "Unsupported source country",
                "BATCH_ID": batch_id,
            })
            continue

        mapping = COLUMN_MAPPINGS[country]

        record = {
            "MEMBER_ID": None,  # country-scoped technical key; not a global identity
            "SOURCE_MEMBER_ID": None,
            "SOURCE_MEMBER_KEY": None,
            "MEMBER_NAME": None,
            "TIER_CODE": None,
            "DOB": None,
            "ENROLLMENT_DATE": None,
            "FLIGHT_DATE": None,
            "COUNTRY_CODE": country,
            "SOURCE_COUNTRY": country,
            "MEMBER_TYPE": None,
            "SOURCE_FILE": source_file,
            "SOURCE_ROW_NUMBER": source_row_number,
            "BATCH_ID": batch_id,
        }

        for target_column, source_column in mapping.items():

            value = row.get(source_column)

            if target_column in (
                "DOB",
                "ENROLLMENT_DATE",
                "FLIGHT_DATE",
            ):
                value = parse_date(value, country)

            record[target_column] = (
                None if is_missing(value) else value
            )

        source_id = record["SOURCE_MEMBER_ID"]

        if not is_missing(source_id):
            # Excel may expose integer identifiers as floats (for example 1.0).
            # Normalize integral numeric IDs to "1" before building the key.
            if isinstance(source_id, (int, float)) and float(source_id).is_integer():
                source_id = str(int(source_id))
            else:
                source_id = str(source_id).strip()
            record["SOURCE_MEMBER_ID"] = source_id
            record["SOURCE_MEMBER_KEY"] = f"{country}:{source_id}"
            # Country-qualified technical key prevents collisions between
            # repeated country-local IDs. It is NOT a global person identity.
            record["MEMBER_ID"] = record["SOURCE_MEMBER_KEY"]

        errors = []

        source_key = record["SOURCE_MEMBER_KEY"]
        if source_key is not None:
            if source_key in seen_source_member_keys:
                errors.append((
                    "DUPLICATE_SOURCE_MEMBER_ID",
                    "Duplicate source member ID within the same country feed",
                ))
            else:
                seen_source_member_keys.add(source_key)

        if is_missing(record["SOURCE_MEMBER_ID"]):
            errors.append((
                "MISSING_MEMBER_ID",
                "Member ID is mandatory but missing",
            ))

        if is_missing(record["MEMBER_NAME"]):
            errors.append((
                "MISSING_MEMBER_NAME",
                "Member Name is mandatory but missing",
            ))

        if record["ENROLLMENT_DATE"] is None:
            errors.append((
                "INVALID_ENROLLMENT_DATE",
                "Enrollment Date is missing or invalid",
            ))

        if errors:
            for error_code, reason in errors:
                rejected_records.append({
                    "SOURCE_COUNTRY": country,
                    "SOURCE_FILE": source_file,
                    "SOURCE_ROW_NUMBER": source_row_number,
                    "SOURCE_MEMBER_ID": source_id,
                    "RAW_RECORD": raw_record,
                    "ERROR_CODE": error_code,
                    "REJECTION_REASON": reason,
                    "BATCH_ID": batch_id,
                })
        else:
            valid_records.append(record)

    valid_df = pd.DataFrame(valid_records)

    rejected_columns = [
        "SOURCE_COUNTRY",
        "SOURCE_FILE",
        "SOURCE_ROW_NUMBER",
        "SOURCE_MEMBER_ID",
        "RAW_RECORD",
        "ERROR_CODE",
        "REJECTION_REASON",
        "BATCH_ID",
    ]

    rejected_df = pd.DataFrame(
        rejected_records,
        columns=rejected_columns,
    )

    return valid_df, rejected_df
