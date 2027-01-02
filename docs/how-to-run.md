# How to run the GAP

[Português](como-executar.md) · [Back to the README](../README.en.md)

Requirements: Python 3.11 to 3.13 and [uv](https://docs.astral.sh/uv/). Run the commands from the project root.

## App

```bash
uv sync
uv run streamlit run app/main.py
```

It needs neither a key nor the Olist files.

## Tests

```bash
uv sync --extra dev
uv run pytest
```

The tests use synthetic data.

## Key to publish

It is needed only to publish, export to Power BI or build the published dbt mart. Create it once, directly in `.env`, without displaying it:

```bash
uv run python -c "import secrets; open('.env', 'a').write('\nGAP_PSEUDONYMIZATION_KEY=' + secrets.token_hex(32) + '\n')"
```

- Keep a copy in a password vault and do not commit it.
- Without the key, these steps stop with an error.
- If the key changes, all codes change and the outputs must be generated again.

The full pipeline also needs the Olist files, which are not distributed here.

## Demos on other tools

| Tool | Guide | What you need |
|---|---|---|
| n8n | [Local workflow](../workflows/n8n/local/README.md) | Docker and the Olist files |
| Snowflake | [Test load](../sql/snowflake/README.md) | Your own trial account |
| Microsoft Fabric | [Test load](../fabric/README.md) | Your own capacity, which may have a cost |
