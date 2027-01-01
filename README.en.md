# Governed Analytics Platform

[Português](README.md) · **English** · [Portfolio](https://www.samuelmaia-analytics.com.br/)

Inconsistent data can reach executive reports when quality, privacy and publication criteria are handled outside the pipeline. I built the GAP to check these conditions during processing and record the decision before consumption, so technical teams can investigate inconsistencies and understand why data is published or withheld.

**[Open the GAP on Streamlit](https://governed-analytics-platform.streamlit.app/)** · [![CI](https://github.com/samuelmaia-analytics/governed-analytics-platform-public/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/samuelmaia-analytics/governed-analytics-platform-public/actions/workflows/ci.yml)

## How it works

```mermaid
flowchart LR
    A[Inventory and standardization] --> B[Analytical table]
    B --> C[Classification, contracts and rules]
    C --> D[Quality checks]
    D --> E{Publication Gate}
    E -->|Approved| F[Publication and semantic models]
    F --> G[Monitoring, lineage and Power BI]
    E -->|Blocked| H[Stops without publishing]
```

The Gate uses the checks of the current run and the privacy controls. A failed check blocks publication, and the decision is saved in PostgreSQL with its reason, whether it approves or blocks.

## What is in this repository

| Topic | Where |
|---|---|
| Ingestion, transformation, quarantine and reconciliation in Python | [`src/`](src/) |
| dbt models and tests with DuckDB | [`dbt/`](dbt/) |
| Analytical queries and PostgreSQL structure | [`sql/`](sql/) |
| Schema, quality, privacy and publication contracts | [`contracts/`](contracts/) |
| Publication Gate, with approve, review or block decisions | [`src/publication_gate.py`](src/publication_gate.py) |
| Published codes keyed with a secret (HMAC-SHA-256) | [`src/pseudonymization.py`](src/pseudonymization.py) |
| Lineage and run evidence | [`src/lineage.py`](src/lineage.py) · [`src/publication_provenance/`](src/publication_provenance/) |
| Streamlit app | [`app/`](app/) |
| FastAPI service with Bearer authentication | [`src/api.py`](src/api.py) |
| Governance assistant that answers with its retrieved sources | [`src/public_governance_rag.py`](src/public_governance_rag.py) · [`docs/public-rag/`](docs/public-rag/) |
| Automation with n8n: local Docker workflow and recorded executions | [`workflows/n8n/local/`](workflows/n8n/local/) |
| Optional Snowflake query, read-only commands | [`src/snowflake_connector.py`](src/snowflake_connector.py) |
| Test on Snowflake with public Olist data | [`sql/snowflake/`](sql/snowflake/) |
| Test on Microsoft Fabric and Power BI with the same data | [`fabric/`](fabric/) |
| Automated tests | [`tests/`](tests/) |

Processing runs locally. The workflows in [`.github/workflows/`](.github/workflows/) check tests, lint, security, policy and publication, and another one opens the demo every day to keep it available.

## When the data fails

Four local n8n executions, on December 29 and 30, 2026, show how the pipeline reacts. They used the public Olist files, which are not distributed here.

| Scenario | What happened |
|---|---|
| Complete files | Finished, with all 25 quality checks approved |
| Orders file missing | Stopped before processing |
| Reviews file cut to 1,000 rows | Stopped by a failed quality check |
| 50 defects added to the items on purpose | 50 rows set aside in quarantine; the rest was processed |

None of them published data: the privacy analysis recommended blocking publication of the two that finished. See the [recorded executions](workflows/n8n/local/evidence/executions.json) and [how to repeat them](workflows/n8n/local/README.md).

## Limits of this edition

- **Data:** the revenue, seller and retention pages use [real Olist totals](data/public/olist_totals_v1.json), with no individual rows and no group smaller than 10. The other pages use a [synthetic sample](docs/operations/synthetic_public_dataset_manifest.md). The full pipeline needs input data that is not distributed here.
- **Snowflake and Fabric:** on December 30, 2026, I loaded the real, public Olist data into both platforms and repeated the calculations, once in each. The totals by month and region and by state matched the [totals file](data/public/olist_totals_v1.json); in Fabric, so did the Power BI measures. The repository has the code and the recorded checks for [Snowflake](sql/snowflake/evidence/olist_evidence.json) and [Fabric](fabric/evidence/olist_evidence.json). The site does not connect to Fabric.
- **Publication Gate:** publishing and the Power BI export run only through `scripts/run_governance_pipeline.py`, after an approved decision in PostgreSQL. Other commands refuse these steps, but Python code that imports the internal functions can still bypass them.
- **Privacy:** published codes are pseudonyms, and the data is not anonymous. Only the order date is published, not the time, but dates and values together may still allow reidentification by matching.
- **n8n:** it runs on a local computer, only while the computer and the container are on. The dashboard shows recorded executions, not a live status.
- **Snowflake query page:** it needs your own configuration. The filter reads only the text of the command, so the Snowflake role must also be limited to reading.
- **Azure and AWS:** reference architectures, not deployments. Each page separates the local workflow (**AS-IS**) from the cloud proposal (**TO-BE**) and has a text description. The diagrams are kept outside this repository and appear only after their SHA-256 and the revocation policy are checked.

## Running it and documentation

Requirements: Python 3.11 to 3.13 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run streamlit run app/main.py
```

The app needs no key. To publish, export to Power BI or build the published dbt mart, create the key once, directly in `.env`, without displaying it:

```bash
python -c "import secrets; open('.env', 'a').write('\nGAP_PSEUDONYMIZATION_KEY=' + secrets.token_hex(32) + '\n')"
```

Keep a copy in a password vault and do not commit it. Without the key, these steps stop with an error. If it changes, all codes change and the outputs must be generated again.

To run the tests, install the development dependencies too:

```bash
uv sync --extra dev
uv run pytest
```

Most of the documentation is in Portuguese:

- [Local layers](docs/architecture/local_data_lake.md)
- [Data contracts](docs/data_contracts.md)
- [Public scope](docs/governance/public_scope.md)

[Governed AI Foundry](https://github.com/samuelmaia-analytics/governed-ai-foundry) is a separate project with its own repository and documentation.

## Author and license

Personal project by [Samuel Maia](https://github.com/samuelmaia-analytics), independent of Avanade and its clients.

The code is licensed under [CC BY-NC 4.0](LICENSE). The totals derive from the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), under CC BY-NC-SA 4.0, cleaned, joined and summed.
