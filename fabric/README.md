# Microsoft Fabric trial

Loads the real orders, items and customers of the public Olist data into a Lakehouse,
applies the rules of the project in Spark SQL and compares the tables and the Power BI
measures with the approved totals. The site does not connect to Fabric.

Run on Fabric on 2026-12-30: the 6 checks passed. The record is in
`evidence/olist_evidence.json`. The tests run the same SQL in DuckDB, without Fabric.

## Before you start

This edition does not ship the approved totals file, `data/public/olist_totals_v1.json`.
Without it, the scripts stop with "The Olist totals are not authorized for this use".
Build the analytical table with the Olist files, run `scripts/build_olist_totals.py`,
review the result and add its SHA-256 to `config/public_distribution_authorizations.json`
in your copy, with the purpose `olist_totals_dashboard`.

With the original Kaggle files, the SHA-256 is the one in `APPROVED_SHA256` in the notebook,
and nothing else is needed. If yours is different, find out why before you approve it, and
then write it in `APPROVED_SHA256`, or the notebook stops before loading anything.

## Account and cost

Do not use an employer's account without permission. With a personal e-mail, Microsoft
asks you to create an Azure account and then a Microsoft Entra ID user.

- **Free trial:** 60 days. New accounts may not be eligible; in this test Fabric answered
  "unable to start the trial at this time".
- **F capacity:** charged by the hour until it is paused or deleted. This test used the
  credit of an Azure free account, an F4 capacity and capacity overage off. The portal
  suggests F64, which costs 16 times as much. Personal accounts cannot create the capacity:
  give the Entra ID user the Contributor role on a new resource group only.

Save the evidence before deleting anything.

- [Start a trial with a personal e-mail](https://learn.microsoft.com/en-us/fabric/fundamentals/free-trial-account-personal-email)
- [Trial capacity](https://learn.microsoft.com/en-us/fabric/fundamentals/fabric-trial)
- [Buy an F capacity](https://learn.microsoft.com/en-us/fabric/enterprise/buy-subscription)

## Steps

1. Prepare the files. Nothing is sent. `--source` is the folder with the Olist CSV files.
   City, postal code, reviews and the identifier shared by a customer's orders are left
   out.

   ```powershell
   .venv\Scripts\python.exe scripts\fabric_olist.py --source <folder> --folder C:\GAP-Fabric
   ```

2. Create a workspace on the capacity and a Lakehouse in it. Leave the
   **Lakehouse schemas** option off: the table names have no schema.
3. Upload the 5 files of that folder to the **Files** folder of the Lakehouse.
4. Import `gap_olist.ipynb`, attach the Lakehouse as the default one and run all cells.
5. Create a semantic model with `monthly_region` and `customer_state` only, and add the
   measures of `measures.dax`. Do not relate the two tables: both have the same orders,
   summed in different ways.
6. Write the model name in `SEMANTIC_MODEL` and run the notebook again.
7. Download `gap_fabric_evidence.json` from **Files** and review it.
8. Delete the workspace and then the resource group of the capacity. The `raw_` and
   `core_` tables have individual rows, so do not share the workspace before that.

## What the notebook checks

- The files are there and the totals are the approved ones; otherwise nothing is loaded.
- Every loaded item is in the result or in the Quarantine.
- Every value of each month, region and state matches the approved totals.
- The Power BI measures match, when the model name is filled in.

A failed check is recorded in the evidence and fails the run.
