# SkyPoints Data Engineering Assessment

A small batch ETL implementation using Python, Pandas and Snowflake. This repository is designed as an assessment-scale demonstration, not a production system proven at billions of records per day.

## Project structure

```text
incubyte-data-engineering-assessment/
├── src/
│   ├── ingestion.py
│   ├── normalization.py
│   ├── snowflake_connection.py
│   ├── snowflake_loader.py
│   └── redemption_pipeline.py
├── sql/
│   ├── 01_create_tables.sql
│   ├── 02_process_members.sql
│   └── 03_data_quality.sql
├── tests/
├── docs/architecture.md
├── run_pipeline.py
├── run_redemption_pipeline.py
├── requirements.txt
├── .env.example
└── .gitignore
```

## What it does

1. Reads country-specific Excel member files with Python/Pandas.
2. Normalizes differing source column names into a canonical member structure.
3. Validates required fields and separates rejected rows with reasons.
4. Loads original member records to the raw layer and valid/rejected records to Snowflake.
5. Assigns a deterministic country-scoped technical member key (`COUNTRY:SOURCE_ID`) so repeated local IDs across countries do not collide. This is not a globally mastered person ID.
6. Derives member age and the stale-member flag in Snowflake.
7. Loads members into the AUS, IND and USA target tables.
8. Reads partner redemption JSON, preserves the raw payload, flattens transactions with Snowflake `LATERAL FLATTEN`, and merges transactions into staging.

## Setup

Use Python 3.10+ (tested with Python 3.12). From the project root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your local credentials (never commit `.env`):

```text
SNOWFLAKE_ACCOUNT=your_account_identifier
SNOWFLAKE_USER=your_username
SNOWFLAKE_PASSWORD=your_password
SNOWFLAKE_WAREHOUSE=your_warehouse
SNOWFLAKE_DATABASE=SKYPOINTS_DB
SNOWFLAKE_SCHEMA=RAW
SNOWFLAKE_ROLE=your_role
```

If using browser SSO instead of a password, omit `SNOWFLAKE_PASSWORD`; the connector uses external browser authentication.

Place the three source workbooks in `data/raw/`: `AUS.xlsx`, `IND.xlsx`, and `USA.xlsx`. Place the partner JSON file at `data/raw/redemptions_sample.json`. These input files and `.env` are excluded from Git.

## Run

Create Snowflake tables first by executing `sql/01_create_tables.sql` in Snowsight. Then run the member pipeline:

```powershell
python run_pipeline.py
```

Copy the printed batch ID. In the same Snowflake worksheet session, set that value in `sql/02_process_members.sql` where it says `PASTE_BATCH_ID_HERE`, then execute the script. It calculates AGE/STALE_MEMBER and merges records into the three country targets.

Run the redemption pipeline:

```powershell
python run_redemption_pipeline.py
```

Run data-quality checks in Snowsight using `sql/03_data_quality.sql`.

`sql/04_latest_record_wins_demo.sql` is a separate synthetic demonstration of the
`ROW_NUMBER()` latest-record pattern and country routing. It is not run as part of
the supplied-file pipeline because the source workbooks lack a global member ID
and source update timestamp.

Run automated tests locally:

```powershell
python -m pytest -q
```

The included unit tests do not require a Snowflake connection. They validate
Python ingestion, normalization, key construction, and redemption payload rules.
Run the SQL scripts in your own Snowflake environment to validate integration.

## Key design decisions

- **Raw preservation:** source member rows and original redemption JSON are retained for traceability.
- **Canonical staging:** country-specific source schemas are mapped to a shared member schema.
- **Reject handling:** invalid mandatory fields are recorded separately with error codes and source context.
- **Batch traceability:** every load carries a batch ID. Member batches already loaded are rejected to avoid duplicate reprocessing. Redemption transactions are merged using the assumed transaction key `(MEMBER_ID, TRANSACTION_ID, PARTNER)`.
- **Semi-structured data:** `LATERAL FLATTEN` converts the redemption array into one relational row per transaction.

## Important limitations to explain

1. The provided country Excel samples use local IDs and do not contain a trustworthy global member identifier or source-update timestamp. Therefore, the true cross-country “latest record wins” requirement cannot be safely executed against those sample files. The repository demonstrates the ranking/movement logic with synthetic test data; it does not claim that this is integrated with the real source feed.
2. Country target tables are currently provided for AUS, IND and USA. Other country codes need an explicit target or exception-handling strategy.
3. The redemption transaction key is an implementation assumption and should be confirmed with the source/partner contract.
4. The sample is small. For very high volumes, use staged files and Snowflake bulk loading (for example, `COPY INTO`), partitioned/batched processing, monitoring and operational retry controls. No billions-per-day throughput claim is made.
5. The assessment specification marks Member Name as the key column while Member ID is mandatory but marked non-key. Confirm the intended business key with the source owner. `MEMBER_ID` in this implementation is a country-scoped technical key (`AUS:1`, `USA:1`, etc.), not a source-provided global ID. The redemption feed's `member_id` cannot be safely joined to these profiles without a source-provided crosswalk.

## Interview summary

“I built a batch ETL flow with Python, Pandas and Snowflake. Python ingests and normalizes the country files, assigns collision-safe country-scoped technical keys, validates mandatory fields and separates rejects. Snowflake stores raw data, derives age and stale-member status, and loads country targets. For partner redemptions, the pipeline preserves raw JSON, uses `LATERAL FLATTEN` to create transaction rows, validates them and merges them into staging. The supplied feeds do not provide a global member identifier or source update timestamp, so cross-country identity resolution and redemption-to-profile matching require a source crosswalk and are not claimed as complete.”
