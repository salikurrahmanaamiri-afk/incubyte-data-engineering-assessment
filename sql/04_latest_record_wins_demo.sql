-- SYNTHETIC DEMONSTRATION ONLY.
-- The supplied workbooks do not contain a global member ID or source update
-- timestamp. Do not use this synthetic data as evidence of production matching.
-- This demonstrates the SQL pattern once those source attributes exist.

CREATE OR REPLACE TEMP TABLE DEMO_MEMBER_EVENTS (
    GLOBAL_MEMBER_ID VARCHAR,
    SOURCE_UPDATED_AT TIMESTAMP_NTZ,
    SOURCE_SEQUENCE NUMBER,
    COUNTRY_CODE VARCHAR(5),
    MEMBER_NAME VARCHAR(100)
);

INSERT INTO DEMO_MEMBER_EVENTS VALUES
('GLOBAL-100', '2025-01-10 09:00:00', 1, 'AUS', 'Taylor'),
('GLOBAL-100', '2025-03-12 10:00:00', 2, 'IND', 'Taylor');

-- Select the latest source event for each global member.
CREATE OR REPLACE TEMP TABLE DEMO_LATEST_MEMBER AS
SELECT *
FROM DEMO_MEMBER_EVENTS
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY GLOBAL_MEMBER_ID
    ORDER BY SOURCE_UPDATED_AT DESC, SOURCE_SEQUENCE DESC
) = 1;

SELECT * FROM DEMO_LATEST_MEMBER;

-- Route only the winning record to its current country.
-- In a production model, first reconcile/delete the previous country row
-- using GLOBAL_MEMBER_ID, then MERGE the winner into the new country target.
SELECT
    GLOBAL_MEMBER_ID,
    COUNTRY_CODE AS CURRENT_COUNTRY,
    MEMBER_NAME,
    SOURCE_UPDATED_AT
FROM DEMO_LATEST_MEMBER;
