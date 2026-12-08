# SkyPoints Pipeline Architecture

## Member pipeline

```text
AUS.xlsx / USA.xlsx / IND.xlsx
            |
            v
     Python + Pandas
   (read and normalize)
            |
       +----+----+
       |         |
    Valid     Rejected
       |         |
       v         v
 RAW_MEMBERS  REJECTED_RECORDS_V2
       |
       v
 STG_MEMBERS
       |
       +--> derive AGE and STALE_MEMBER
       |
       v
 TARGET_AUS / TARGET_IND / TARGET_USA
```

## Redemption pipeline

```text
Partner JSON file
       |
       v
Python structural and business validation
       |
       v
RAW_REDEMPTIONS (VARIANT payload)
       |
       v
LATERAL FLATTEN
       |
       v
STG_REDEMPTIONS (one row per transaction)
```

## Reliability decisions

- The member batch ID is a SHA-256 fingerprint of the three input workbooks. The redemption batch ID is a SHA-256 fingerprint of the JSON file.
- Loaders check the raw table for an existing batch before inserting. This prevents accidental reprocessing of the exact same file set.
- Member raw, staging and rejection inserts are committed in one Snowflake transaction.
- Redemption raw insert and staging MERGE are committed in one Snowflake transaction.
- Redemption input validation checks required fields, strict `YYYYMMDD` dates, duplicate transaction IDs within the file, non-negative numeric miles and allowed statuses.

## Known source limitations

The supplied Excel files do not contain a reliable global member identifier or source update timestamp. Their country-local IDs cannot safely establish cross-country identity. Therefore latest-record-wins and country movement are demonstrated with synthetic data and are not represented as production-integrated for these sample files.

The configured country targets cover AUS, IND and USA. Other countries require an explicit routing or exception policy. The redemption merge key assumes `(MEMBER_ID, TRANSACTION_ID, PARTNER)` is unique and must be confirmed with the partner contract.

This is an assessment-scale batch pipeline. The sample data and implementation do not prove capacity for billions of records per day.
