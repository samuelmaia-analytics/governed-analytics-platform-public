# Governed Analytics Platform

[Português](#governed-analytics-platform) · [English](#english) · [Portfólio / Portfolio](https://www.samuelmaia-analytics.com.br/)

Dados inconsistentes podem chegar a relatórios executivos quando os critérios de qualidade, privacidade e publicação ficam separados do pipeline. Construí o GAP para verificar essas condições durante o processamento e registrar a decisão antes do consumo. Assim, equipes técnicas podem investigar inconsistências e entender por que um dado segue para publicação ou fica retido.

**[Conheça o GAP no Streamlit](https://governed-analytics-platform.streamlit.app/)** · [Verificações no GitHub Actions](https://github.com/samuelmaia-analytics/governed-analytics-platform-public/actions)

## O que há neste repositório

| Tema | Onde está |
|---|---|
| Ingestão, transformação, quarentena e reconciliação em Python | [`src/`](src/) |
| Modelos e testes dbt com DuckDB | [`dbt/`](dbt/) |
| Consultas analíticas e estrutura do PostgreSQL | [`sql/`](sql/) |
| Contratos de schema, qualidade, privacidade e publicação | [`contracts/`](contracts/) |
| Publication Gate, com decisões de aprovar, revisar ou bloquear | [`src/publication_gate.py`](src/publication_gate.py) |
| Lineage e evidências de execução | [`src/lineage.py`](src/lineage.py) · [`src/publication_provenance/`](src/publication_provenance/) |
| Aplicação Streamlit | [`app/`](app/) |
| API FastAPI com autenticação Bearer | [`src/api.py`](src/api.py) |
| Assistente de governança que responde com as fontes recuperadas | [`src/public_governance_rag.py`](src/public_governance_rag.py) · [`docs/public-rag/`](docs/public-rag/) |
| Modelos de automação n8n | [`workflows/n8n/`](workflows/n8n/) |
| Testes automatizados | [`tests/`](tests/) |

O processamento roda localmente. Os workflows de [`.github/workflows/`](.github/workflows/) verificam testes, lint, segurança, política e publicação, e outro abre a demonstração todos os dias para mantê-la disponível.

## Limites desta edição

- **Dados:** o repositório traz uma [amostra sintética](docs/operations/synthetic_public_dataset_manifest.md). O pipeline completo requer dados de entrada que não são distribuídos aqui.
- **Publication Gate:** `scripts/run_governance_pipeline.py` consulta o gate antes de publicar. `src/run_platform_pipeline.py` executa as etapas sem essa consulta.
- **Privacidade:** os códigos publicados usam SHA-256 sem chave secreta. Isso é pseudonimização, não anonimização.
- **Azure e AWS:** são arquiteturas de referência, sem implantação. As páginas separam o fluxo local (**AS-IS**) da proposta em nuvem (**TO-BE**) e têm descrição em texto. Os diagramas ficam fora deste repositório e só aparecem depois da conferência do SHA-256 e da política de revogação.

## Execução e documentação

Com Python 3.11 ou superior e as dependências de `pyproject.toml` instaladas em um ambiente isolado:

```bash
python -m streamlit run app/main.py
```

Para testar o código, instale também as dependências de desenvolvimento e execute `python -m pytest tests`.

- [Camadas locais](docs/architecture/local_data_lake.md)
- [Contratos de dados](docs/data_contracts.md)
- [Escopo público](docs/governance/public_scope.md)

O [Governed AI Foundry](https://github.com/samuelmaia-analytics/governed-ai-foundry) é um projeto separado, com repositório e documentação próprios.

## English

Inconsistent data can reach executive reports when quality, privacy and publication criteria are handled outside the pipeline. I built the GAP to check these conditions during processing and record the decision before consumption, so technical teams can investigate inconsistencies and understand why data is published or withheld.

This repository contains the Python pipeline with quarantine and reconciliation (`src/`), dbt models with DuckDB (`dbt/`), versioned contracts (`contracts/`), a Publication Gate with approve, review and block decisions, lineage, a Streamlit app (`app/`), an authenticated FastAPI service, a governance assistant that answers with its retrieved sources, n8n templates and automated tests. Processing runs locally, and GitHub Actions checks tests, lint, security, policy and publication safety.

Limits of this edition:

- **Data:** the repository ships a [synthetic sample](docs/operations/synthetic_public_dataset_manifest.md). The full pipeline needs input data that is not distributed here.
- **Publication Gate:** `scripts/run_governance_pipeline.py` consults the gate before publishing. `src/run_platform_pipeline.py` runs the steps without it.
- **Privacy:** published codes use SHA-256 without a secret key. This is pseudonymization, not anonymization.
- **Azure and AWS:** reference architectures, not deployments. Each page separates the local workflow (**AS-IS**) from the cloud proposal (**TO-BE**) and has a text description. The diagrams are kept outside this repository and appear only after their SHA-256 and the revocation policy are checked.

To run it, install the dependencies declared in `pyproject.toml` in an isolated environment and run `python -m streamlit run app/main.py`. Run the tests with `python -m pytest tests`. See the [public scope](docs/governance/public_scope.md) for distribution boundaries.

[Governed AI Foundry](https://github.com/samuelmaia-analytics/governed-ai-foundry) is a separate project with its own repository and documentation.
