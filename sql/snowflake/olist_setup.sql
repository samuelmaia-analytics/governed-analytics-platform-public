-- Real Olist data in the trial account. Run it once, after setup.sql.
-- scripts/snowflake_olist.py fills in the public key.
USE ROLE ACCOUNTADMIN;

-- Individual rows stay in raw and core. Without Time Travel, a removed row is not kept.
CREATE TRANSIENT SCHEMA gap_trial.olist_raw DATA_RETENTION_TIME_IN_DAYS = 0;
CREATE TRANSIENT SCHEMA gap_trial.olist_core DATA_RETENTION_TIME_IN_DAYS = 0;
CREATE TRANSIENT SCHEMA gap_trial.olist_mart DATA_RETENTION_TIME_IN_DAYS = 0;

-- Loads and transforms. It cannot change the account, users or other schemas.
CREATE ROLE gap_loader;
GRANT USAGE ON WAREHOUSE gap_trial_wh TO ROLE gap_loader;
GRANT USAGE ON DATABASE gap_trial TO ROLE gap_loader;
GRANT USAGE, CREATE TABLE, CREATE STAGE ON SCHEMA gap_trial.olist_raw TO ROLE gap_loader;
GRANT USAGE, CREATE TABLE ON SCHEMA gap_trial.olist_core TO ROLE gap_loader;
GRANT USAGE, CREATE TABLE ON SCHEMA gap_trial.olist_mart TO ROLE gap_loader;

-- The application reads the totals only, never the individual rows.
GRANT USAGE ON SCHEMA gap_trial.olist_mart TO ROLE gap_reader;
GRANT SELECT ON FUTURE TABLES IN SCHEMA gap_trial.olist_mart TO ROLE gap_reader;

CREATE USER gap_trial_loader
  TYPE = SERVICE
  DEFAULT_ROLE = gap_loader
  DEFAULT_WAREHOUSE = gap_trial_wh
  RSA_PUBLIC_KEY = '{{PUBLIC_KEY}}';
GRANT ROLE gap_loader TO USER gap_trial_loader;
