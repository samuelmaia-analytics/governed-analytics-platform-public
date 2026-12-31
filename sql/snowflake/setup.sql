-- Snowflake trial for GAP: smallest warehouse, spending limit and a read-only role.
-- scripts/snowflake_trial.py fills in the public key and adds the data.
USE ROLE ACCOUNTADMIN;

-- Stops the warehouse after 2 credits. It never resets. An Adaptive warehouse, which
-- some accounts create by default, is disabled instead.
CREATE RESOURCE MONITOR gap_trial_monitor WITH
  CREDIT_QUOTA = 2
  FREQUENCY = NEVER
  START_TIMESTAMP = IMMEDIATELY
  TRIGGERS ON 80 PERCENT DO NOTIFY
           ON 100 PERCENT DO SUSPEND_IMMEDIATE;

CREATE WAREHOUSE gap_trial_wh WITH
  WAREHOUSE_SIZE = 'XSMALL'
  AUTO_SUSPEND = 60
  AUTO_RESUME = TRUE
  INITIALLY_SUSPENDED = TRUE
  RESOURCE_MONITOR = gap_trial_monitor
  STATEMENT_TIMEOUT_IN_SECONDS = 60;

CREATE DATABASE gap_trial;
CREATE SCHEMA gap_trial.demo;
USE WAREHOUSE gap_trial_wh;
USE SCHEMA gap_trial.demo;

-- Totals of the public Olist data, without individual rows.
CREATE TABLE monthly_region (
  month VARCHAR(7) NOT NULL,
  region VARCHAR(20) NOT NULL,
  orders INTEGER NOT NULL,
  items INTEGER NOT NULL,
  gmv DECIMAL(14, 2) NOT NULL,
  evaluable INTEGER NOT NULL,
  late INTEGER NOT NULL
);
CREATE TABLE customer_state (
  state VARCHAR(10) NOT NULL,
  orders INTEGER NOT NULL,
  items INTEGER NOT NULL,
  gmv DECIMAL(14, 2) NOT NULL,
  evaluable INTEGER NOT NULL,
  late INTEGER NOT NULL
);

-- {{DATA}}

-- The application only reads. It signs in with a key, never with a password.
CREATE ROLE gap_reader;
GRANT USAGE ON WAREHOUSE gap_trial_wh TO ROLE gap_reader;
GRANT USAGE ON DATABASE gap_trial TO ROLE gap_reader;
GRANT USAGE ON SCHEMA gap_trial.demo TO ROLE gap_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA gap_trial.demo TO ROLE gap_reader;

CREATE USER gap_trial_reader
  TYPE = SERVICE
  DEFAULT_ROLE = gap_reader
  DEFAULT_WAREHOUSE = gap_trial_wh
  RSA_PUBLIC_KEY = '{{PUBLIC_KEY}}';
GRANT ROLE gap_reader TO USER gap_trial_reader;
