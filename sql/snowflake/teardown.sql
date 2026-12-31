-- Removes only what setup.sql and olist_setup.sql created, including the individual
-- rows of the Olist data. Run it after the evidence is saved.
USE ROLE ACCOUNTADMIN;
DROP USER IF EXISTS gap_trial_loader;
DROP USER IF EXISTS gap_trial_reader;
DROP DATABASE IF EXISTS gap_trial;
DROP ROLE IF EXISTS gap_loader;
DROP ROLE IF EXISTS gap_reader;
DROP WAREHOUSE IF EXISTS gap_trial_wh;
DROP RESOURCE MONITOR IF EXISTS gap_trial_monitor;
