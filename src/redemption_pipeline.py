import json
import hashlib
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

from src.snowflake_connection import get_snowflake_connection


def load_redemption_json(file_path):
    """Read and validate a partner redemption JSON file."""

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(path)

    with path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    if not isinstance(payload, dict):
        raise ValueError("Redemption payload must be a JSON object")

    required = ["member_id", "feed_date", "redemptions"]

    for field in required:
        if not payload.get(field):
            raise ValueError(f"Missing mandatory field: {field}")

    if not isinstance(payload["redemptions"], list):
        raise ValueError("redemptions must be a list")

    if not payload["redemptions"]:
        raise ValueError("No redemption transactions found")

    # Validate feed date strictly (YYYYMMDD).
    try:
        feed_date = datetime.strptime(
            str(payload["feed_date"]), "%Y%m%d"
        ).date()
    except (TypeError, ValueError):
        raise ValueError("feed_date must be a valid YYYYMMDD date")

    seen_keys = set()

    for txn in payload["redemptions"]:
        if not isinstance(txn, dict):
            raise ValueError("Each redemption transaction must be an object")
        for field in [
            "txn_id",
            "txn_date",
            "partner",
            "miles_redeemed",
            "status"
        ]:
            if txn.get(field) is None:
                raise ValueError(f"Missing transaction field: {field}")

        transaction_key = (str(txn["txn_id"]), str(txn["partner"]))
        if transaction_key in seen_keys:
            raise ValueError(
                f"Duplicate transaction key: {transaction_key}"
            )

        seen_keys.add(transaction_key)

        try:
            transaction_date = datetime.strptime(
                str(txn["txn_date"]), "%Y%m%d"
            ).date()
        except (TypeError, ValueError):
            raise ValueError("txn_date must be a valid YYYYMMDD date")

        if transaction_date > feed_date:
            raise ValueError("txn_date cannot be later than feed_date")

        try:
            miles = Decimal(str(txn["miles_redeemed"]))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("miles_redeemed must be numeric")
        if not miles.is_finite() or miles < 0:
            raise ValueError("miles_redeemed must be a finite non-negative number")

        if txn["status"] not in {
            "COMPLETED", "PENDING", "FAILED"
        }:
            raise ValueError(
                f"Invalid transaction status: {txn['status']}"
            )

    return payload


def load_redemption_data(file_path):
    """Load raw JSON and merge flattened transactions."""

    payload = load_redemption_json(file_path)

    connection = None
    cursor = None

    # Stable fingerprint makes reruns of the same file detectable.
    file_hash = hashlib.sha256(Path(file_path).read_bytes()).hexdigest()
    batch_id = f"REDEMPTION_{file_hash[:32]}"

    try:
        connection = get_snowflake_connection()
        connection.autocommit(False)
        cursor = connection.cursor()

        cursor.execute(
            "SELECT COUNT(*) FROM SKYPOINTS_DB.RAW.RAW_REDEMPTIONS WHERE BATCH_ID = %s",
            (batch_id,)
        )
        if cursor.fetchone()[0]:
            connection.rollback()
            return {
                "batch_id": batch_id,
                "transactions_processed": 0,
                "source_file": Path(file_path).name,
                "status": "ALREADY_LOADED"
            }

        # 1. Preserve original JSON in raw layer
        raw_sql = """
            INSERT INTO SKYPOINTS_DB.RAW.RAW_REDEMPTIONS
            (RAW_PAYLOAD, SOURCE_FILE, BATCH_ID)
            SELECT PARSE_JSON(%s), %s, %s
        """

        cursor.execute(
            raw_sql,
            (
                json.dumps(payload, allow_nan=False),
                Path(file_path).name,
                batch_id
            )
        )

        # 2. Flatten and merge transactions
        merge_sql = """
            MERGE INTO SKYPOINTS_DB.STAGING.STG_REDEMPTIONS T
            USING (
                SELECT
                    R.RAW_PAYLOAD:member_id::VARCHAR AS MEMBER_ID,

                    TO_DATE(
                        R.RAW_PAYLOAD:feed_date::VARCHAR,
                        'YYYYMMDD'
                    ) AS FEED_DATE,

                    F.VALUE:txn_id::VARCHAR AS TRANSACTION_ID,

                    TO_DATE(
                        F.VALUE:txn_date::VARCHAR,
                        'YYYYMMDD'
                    ) AS TRANSACTION_DATE,

                    F.VALUE:partner::VARCHAR AS PARTNER,
                    F.VALUE:miles_redeemed::NUMBER(18,2)
                        AS MILES_REDEEMED,
                    F.VALUE:status::VARCHAR AS STATUS,

                    R.BATCH_ID

                FROM SKYPOINTS_DB.RAW.RAW_REDEMPTIONS R,
                LATERAL FLATTEN(
                    INPUT => R.RAW_PAYLOAD:redemptions
                ) F

                WHERE R.BATCH_ID = %s

                QUALIFY ROW_NUMBER() OVER (
                    PARTITION BY
                        R.RAW_PAYLOAD:member_id::VARCHAR,
                        F.VALUE:txn_id::VARCHAR,
                        F.VALUE:partner::VARCHAR
                    ORDER BY R.INGESTED_AT DESC
                ) = 1

            ) S

            ON T.MEMBER_ID = S.MEMBER_ID
            AND T.TRANSACTION_ID = S.TRANSACTION_ID
            AND T.PARTNER = S.PARTNER

            WHEN MATCHED THEN UPDATE SET
                T.FEED_DATE = S.FEED_DATE,
                T.TRANSACTION_DATE = S.TRANSACTION_DATE,
                T.MILES_REDEEMED = S.MILES_REDEEMED,
                T.STATUS = S.STATUS,
                T.BATCH_ID = S.BATCH_ID

            WHEN NOT MATCHED THEN INSERT (
                MEMBER_ID,
                FEED_DATE,
                TRANSACTION_ID,
                TRANSACTION_DATE,
                PARTNER,
                MILES_REDEEMED,
                STATUS,
                BATCH_ID
            )
            VALUES (
                S.MEMBER_ID,
                S.FEED_DATE,
                S.TRANSACTION_ID,
                S.TRANSACTION_DATE,
                S.PARTNER,
                S.MILES_REDEEMED,
                S.STATUS,
                S.BATCH_ID
            )
        """

        cursor.execute(merge_sql, (batch_id,))

        inserted_or_updated = cursor.rowcount

        connection.commit()

        return {
            "batch_id": batch_id,
            "transactions_processed": inserted_or_updated,
            "source_file": Path(file_path).name,
            "status": "LOADED"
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
