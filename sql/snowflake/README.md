# Snowflake trial

Tests the GAP connector on a real Snowflake account, with the approved totals of the
public Olist data. The site does not need it and does not connect to Snowflake.

## Before you start

This edition does not ship the approved totals file, `data/public/olist_totals_v1.json`.
Without it, the scripts stop with "The Olist totals are not authorized for this use".
Build the analytical table with the Olist files, run `scripts/build_olist_totals.py`,
review the result and add its SHA-256 to `config/public_distribution_authorizations.json`
in your copy, with the purpose `olist_totals_dashboard`. With the original Kaggle files, the
SHA-256 is the `totals_sha256` of `fabric/evidence/olist_evidence.json`.

## Cost

The trial account needs no credit card. It ends after 30 days or when the free
balance is used, and the account is then suspended. Do not add a card or upgrade.
`setup.sql` stops its warehouse after 2 credits. The cut is not exact, and it covers this
warehouse only, not other Snowflake features. Do not connect a notebook: it creates a
separate service that this limit does not cover.

Some accounts create an Adaptive warehouse, even with a size in the command. It has no
fixed size and is charged per query. `SHOW WAREHOUSES` tells the type.

## Steps

Use a folder outside the repository: it receives a private key.

1. Create the key and the SQL file. Choose a passphrase when asked.

   ```powershell
   .venv\Scripts\python.exe scripts\snowflake_trial.py prepare --folder C:\GAP-Snowflake
   ```

2. In Snowsight, create a **SQL file**, paste `setup.sql` from that folder and run all
   statements.
3. Run the test. The account identifier has the form `organization-account`.

   ```powershell
   .venv\Scripts\python.exe scripts\snowflake_trial.py run --folder C:\GAP-Snowflake --account <account>
   ```

4. Review `evidence.json`. Run `teardown.sql` in Snowsight when the tests are over.

## What it checks

- The connector signs in with a key and uses the read-only role.
- The role has only `USAGE` and `SELECT`.
- The totals in Snowflake match the approved file.
- The GAP guard refuses a write command, and so does the role when the guard is skipped.

`evidence.json` has no account, user or key. It is not approved for publication.

## Real data

`snowflake_olist.py` sends the orders, items and customers of the public Olist data, and
Snowflake applies the rules of the project. The result must match the approved totals,
which the project computes on its own with pandas and DuckDB.

City, postal code, reviews and the identifier shared by a customer's orders are not sent.
Individual rows stay in the `olist_raw` and `olist_core` schemas, which the application
cannot read, and `teardown.sql` removes them.

1. Create the key of the loader and the SQL file, with the same passphrase.

   ```powershell
   .venv\Scripts\python.exe scripts\snowflake_olist.py prepare --folder C:\GAP-Snowflake
   ```

2. Paste `olist_setup.sql` from that folder into a new SQL file and run all statements.
3. Send the data and run the test. `--source` is the folder with the Olist CSV files.

   ```powershell
   .venv\Scripts\python.exe scripts\snowflake_olist.py run --folder C:\GAP-Snowflake --source <folder> --account <account>
   ```

4. Review `olist_evidence.json`. To see the credits used, run
   `SHOW RESOURCE MONITORS LIKE 'gap_trial_monitor';` in Snowsight.
