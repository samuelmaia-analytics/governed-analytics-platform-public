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
| Códigos publicados com chave secreta (HMAC-SHA-256) | [`src/pseudonymization.py`](src/pseudonymization.py) |
| Lineage e evidências de execução | [`src/lineage.py`](src/lineage.py) · [`src/publication_provenance/`](src/publication_provenance/) |
| Aplicação Streamlit | [`app/`](app/) |
| API FastAPI com autenticação Bearer | [`src/api.py`](src/api.py) |
| Assistente de governança que responde com as fontes recuperadas | [`src/public_governance_rag.py`](src/public_governance_rag.py) · [`docs/public-rag/`](docs/public-rag/) |
| Modelos de automação n8n | [`workflows/n8n/`](workflows/n8n/) |
| Testes automatizados | [`tests/`](tests/) |

O processamento roda localmente. Os workflows de [`.github/workflows/`](.github/workflows/) verificam testes, lint, segurança, política e publicação, e outro abre a demonstração todos os dias para mantê-la disponível.

## Limites desta edição

- **Dados:** o repositório traz uma [amostra sintética](docs/operations/synthetic_public_dataset_manifest.md). O pipeline completo requer dados de entrada que não são distribuídos aqui.
- **Publication Gate:** a publicação e a exportação para o Power BI só rodam por `scripts/run_governance_pipeline.py`, depois de uma decisão aprovada no PostgreSQL. Os outros comandos recusam essas etapas, mas um código Python que importe as funções internas ainda pode contorná-las.
- **Privacidade:** os códigos publicados são pseudônimos, e os dados não são anônimos. O horário do pedido não é publicado, só o dia, mas a data e os valores juntos ainda podem permitir a reidentificação por cruzamento.
- **Azure e AWS:** são arquiteturas de referência, sem implantação. As páginas separam o fluxo local (**AS-IS**) da proposta em nuvem (**TO-BE**) e têm descrição em texto. Os diagramas ficam fora deste repositório e só aparecem depois da conferência do SHA-256 e da política de revogação.

## Execução e documentação

Com Python 3.11 ou superior e as dependências de `pyproject.toml` instaladas em um ambiente isolado:

```bash
python -m streamlit run app/main.py
```

A aplicação não precisa de chave. Para publicar, exportar para o Power BI ou gerar o mart publicado do dbt, crie uma vez a chave dos códigos direto no `.env`, sem exibi-la:

```bash
python -c "import secrets; open('.env', 'a').write('\nGAP_PSEUDONYMIZATION_KEY=' + secrets.token_hex(32) + '\n')"
```

Guarde uma cópia em um cofre de senhas e não a envie ao repositório. Sem a chave, essas etapas param com erro. Se ela mudar, todos os códigos mudam e as saídas precisam ser geradas de novo.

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
- **Publication Gate:** publishing and the Power BI export run only through `scripts/run_governance_pipeline.py`, after an approved decision in PostgreSQL. Other commands refuse these steps, but Python code that imports the internal functions can still bypass them.
- **Privacy:** published codes are pseudonyms keyed with a secret (HMAC-SHA-256), and the data is not anonymous. Only the order date is published, not the time, but dates and values together may still allow reidentification by matching.
- **Azure and AWS:** reference architectures, not deployments. Each page separates the local workflow (**AS-IS**) from the cloud proposal (**TO-BE**) and has a text description. The diagrams are kept outside this repository and appear only after their SHA-256 and the revocation policy are checked.

To run it, install the dependencies declared in `pyproject.toml` in an isolated environment and run `python -m streamlit run app/main.py`. The app needs no key. Publishing, the Power BI export and the published dbt mart need `GAP_PSEUDONYMIZATION_KEY` in `.env`, created with the command shown above. Run the tests with `python -m pytest tests`. See the [public scope](docs/governance/public_scope.md) for distribution boundaries.

[Governed AI Foundry](https://github.com/samuelmaia-analytics/governed-ai-foundry) is a separate project with its own repository and documentation.
