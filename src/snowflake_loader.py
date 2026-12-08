import json
from datetime import date, datetime
from uuid import uuid4

import pandas as pd

from src.snowflake_connection import get_snowflake_connection


def json_serializer(value):
    if value is None:
        return None

    # Handle missing values BEFORE checking date types.
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    if isinstance(value, (date, datetime, pd.Timestamp)):
        return value.isoformat()

    if isinstance(value, dict):
        return {
            key: json_serializer(val)
            for key, val in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [json_serializer(val) for val in value]

    if hasattr(value, "item"):
        return json_serializer(value.item())

    return value


def to_json(value):
    """Serialize data as strict JSON, converting NaN to null."""

    return json.dumps(
        json_serializer(value),
        allow_nan=False
    )


def load_raw_records(cursor, raw_df, batch_id):
    """Load original source records into the raw landing table."""

    if raw_df.empty:
        return 0

    sql = """
        INSERT INTO SKYPOINTS_DB.RAW.RAW_MEMBERS
        (
            RAW_RECORD,
            SOURCE_COUNTRY,
            SOURCE_FILE,
            SOURCE_ROW_NUMBER,
            BATCH_ID
        )
        VALUES (%s, %s, %s, %s, %s)
    """

    rows = []

    for _, row in raw_df.iterrows():
        payload = to_json(row.to_dict())

        rows.append((
            payload,
            row["SOURCE_COUNTRY"],
            row["SOURCE_FILE"],
            int(row["SOURCE_ROW_NUMBER"]),
            batch_id
        ))

    cursor.executemany(sql, rows)

    return len(rows)


def load_staging_records(cursor, valid_df):
    """Load validated and normalized records into staging."""

    if valid_df.empty:
        return 0

    columns = [
        "MEMBER_ID",
        "SOURCE_MEMBER_ID",
        "SOURCE_MEMBER_KEY",
        "MEMBER_NAME",
        "ENROLLMENT_DATE",
        "FLIGHT_DATE",
        "TIER_CODE",
        "DOB",
        "MEMBER_TYPE",
        "COUNTRY_CODE",
        "SOURCE_COUNTRY",
        "SOURCE_FILE",
        "BATCH_ID"
    ]

    placeholders = ", ".join(["%s"] * len(columns))

    sql = f"""
        INSERT INTO SKYPOINTS_DB.STAGING.STG_MEMBERS
        ({", ".join(columns)})
        VALUES ({placeholders})
    """

    rows = []

    for _, row in valid_df.iterrows():
        values = []

        for column in columns:
            value = row[column]

            if pd.isna(value):
                value = None
            elif column in ("MEMBER_ID", "SOURCE_MEMBER_ID"):
                value = str(value)

            values.append(value)

        rows.append(tuple(values))

    cursor.executemany(sql, rows)

    return len(rows)


def load_rejected_records(cursor, rejected_df):
    """Load rejected records into Snowflake."""

    if rejected_df.empty:
        return 0

    sql = """
        INSERT INTO SKYPOINTS_DB.RAW.REJECTED_RECORDS_V2
        (
            REJECTION_ID,
            SOURCE_COUNTRY,
            SOURCE_FILE,
            SOURCE_ROW_NUMBER,
            SOURCE_MEMBER_ID,
            RAW_RECORD,
            ERROR_CODE,
            REJECTION_REASON,
            BATCH_ID
        )
        SELECT
            %s, %s, %s, %s, %s,
            PARSE_JSON(%s),
            %s, %s, %s
    """

    inserted_count = 0

    for _, row in rejected_df.iterrows():
        payload = to_json(row["RAW_RECORD"])

        parameters = (
            str(uuid4()),
            row["SOURCE_COUNTRY"],
            row["SOURCE_FILE"],
            int(row["SOURCE_ROW_NUMBER"]),
            str(row["SOURCE_MEMBER_ID"]),
            payload,
            row["ERROR_CODE"],
            row["REJECTION_REASON"],
            row["BATCH_ID"]
        )

        cursor.execute(sql, parameters)
        inserted_count += 1

    return inserted_count



def load_member_data(raw_df, valid_df, rejected_df):
    """
    Load raw, valid and rejected records in a single transaction.

    All inserts commit together. If any insert fails, all are rolled back.
    """

    # Determine batch ID from whichever DataFrame has records.
    batch_ids = set()

    for df in (raw_df, valid_df, rejected_df):
        if not df.empty and "BATCH_ID" in df.columns:
            batch_ids.update(df["BATCH_ID"].dropna().unique())

    if len(batch_ids) != 1:
        raise ValueError(
            f"Expected exactly one batch ID across input DataFrames; "
            f"found {batch_ids}"
        )

    batch_id = next(iter(batch_ids))

    # Validate that every non-empty DataFrame has the same batch ID.
    for df in (raw_df, valid_df, rejected_df):
        if not df.empty and "BATCH_ID" in df.columns:
            current_ids = set(df["BATCH_ID"].dropna().unique())

            if current_ids != {batch_id}:
                raise ValueError("Batch IDs do not match")

    connection = None
    cursor = None

    try:
        connection = get_snowflake_connection()
        connection.autocommit(False)
        cursor = connection.cursor()

        # Prevent accidental duplicate loading of an identical source batch.
        cursor.execute(
            "SELECT COUNT(*) FROM SKYPOINTS_DB.RAW.RAW_MEMBERS WHERE BATCH_ID = %s",
            (batch_id,)
        )
        existing_batch = cursor.fetchone()[0]
        if existing_batch:
            raise ValueError(
                f"Batch {batch_id} has already been loaded; refusing duplicate load"
            )

        raw_count = load_raw_records(
            cursor,
            raw_df,
            batch_id
        )

        staging_count = load_staging_records(
            cursor,
            valid_df
        )

        rejected_count = load_rejected_records(
            cursor,
            rejected_df
        )

        connection.commit()

        return {
            "batch_id": batch_id,
            "raw": raw_count,
            "staging": staging_count,
            "rejected": rejected_count,
            "total": raw_count
        }

    except Exception:
        if connection:
            connection.rollback()

        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()
