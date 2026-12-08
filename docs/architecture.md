# SkyPoints Data Engineering Pipeline

## 1. Project Overview

An ETL pipeline designed to process airline loyalty
member profiles and mileage redemption transactions.

## 2. Source Data

- Australia member data
- USA member data
- India member data
- Partner airline JSON redemption feed

## 3. Architecture

Source Files
 |
 v
Raw / Landing Layer
 |
 v
Standardization and Validation
 |
 v
Staging Layer
 |
 v
Deduplication and Transformation
 |
 v
Country-Specific Target Tables

JSON Redemption Feed
 |
 v
JSON Flattening
 |
 v
Redemption Transaction Table

## 4. Technology Stack

- Python
- Snowflake SQL
- Pandas
- Pytest
- Git and GitHub

## 5. Important Design Considerations

- Preserve original source records.
- Normalize country-specific schemas.
- Validate mandatory fields.
- Handle invalid dates.
- Identify duplicate records.
- Apply latest-record-wins logic.
- Maintain batch-level traceability.
- Support incremental and repeatable processing.

## 6. Scalability

The production design should support incremental
processing, batch tracking, Snowflake warehouse
scaling, and reliable reprocessing.
