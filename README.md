# Governed Analytics Platform

[Português](#governed-analytics-platform) · [English](#english) · [Portfólio / Portfolio](https://www.samuelmaia-analytics.com.br/)

Dados inconsistentes podem chegar a relatórios executivos quando os critérios de qualidade, privacidade e publicação ficam separados do pipeline. Construí o GAP para verificar essas condições durante o processamento e registrar a decisão antes do consumo. Assim, equipes técnicas podem investigar inconsistências e entender por que um dado segue para publicação ou fica retido.

**[Conheça o GAP no Streamlit](https://governed-analytics-platform.streamlit.app/)** · [![CI](https://github.com/samuelmaia-analytics/governed-analytics-platform-public/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/samuelmaia-analytics/governed-analytics-platform-public/actions/workflows/ci.yml)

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
| Automação com n8n: fluxo local no Docker e execuções registradas | [`workflows/n8n/local/`](workflows/n8n/local/) |
| Consulta opcional ao Snowflake, só com comandos de leitura | [`src/snowflake_connector.py`](src/snowflake_connector.py) |
| Teste no Snowflake com dados públicos da Olist | [`sql/snowflake/`](sql/snowflake/) |
| Teste no Microsoft Fabric e no Power BI com os mesmos dados | [`fabric/`](fabric/) |
| Testes automatizados | [`tests/`](tests/) |

O processamento roda localmente. Os workflows de [`.github/workflows/`](.github/workflows/) verificam testes, lint, segurança, política e publicação, e outro abre a demonstração todos os dias para mantê-la disponível.

## Quando os dados falham

Quatro execuções locais do n8n, em 29 e 30/12/2026, mostram como o pipeline reage. Elas usaram os arquivos públicos do Olist, que não são distribuídos aqui.

| Cenário | O que aconteceu |
|---|---|
| Arquivos completos | Execução concluída, com as 25 checagens de qualidade aprovadas |
| Arquivo de pedidos ausente | Execução interrompida antes do processamento |
| Arquivo de avaliações cortado para 1.000 linhas | Execução interrompida por uma checagem de qualidade reprovada |
| 50 defeitos incluídos de propósito nos itens | 50 linhas separadas na Quarantine; o restante foi processado |

Nenhuma delas publicou dados: a análise de privacidade recomendou bloquear a publicação das duas que terminaram. Veja o [registro das execuções](workflows/n8n/local/evidence/executions.json) e [como repetir](workflows/n8n/local/README.md).

## Limites desta edição

- **Dados:** as páginas de receita, vendedores e retenção usam [totais reais do Olist](data/public/olist_totals_v1.json), sem linhas individuais e sem grupos com menos de 10 registros. As outras usam uma [amostra sintética](docs/operations/synthetic_public_dataset_manifest.md). O pipeline completo requer dados de entrada que não são distribuídos aqui.
- **Snowflake e Fabric:** em 30/12/2026, carreguei os dados reais e públicos da Olist nas duas plataformas e refiz os cálculos, uma vez em cada. Os totais por mês e região e por estado ficaram iguais aos do [arquivo de totais](data/public/olist_totals_v1.json); no Fabric, as medidas do Power BI também. O repositório traz o código e o registro das verificações no [Snowflake](sql/snowflake/evidence/olist_evidence.json) e no [Fabric](fabric/evidence/olist_evidence.json). O site não se conecta ao Fabric.
- **Publication Gate:** a publicação e a exportação para o Power BI só rodam por `scripts/run_governance_pipeline.py`, depois de uma decisão aprovada no PostgreSQL. Os outros comandos recusam essas etapas, mas um código Python que importe as funções internas ainda pode contorná-las.
- **Privacidade:** os códigos publicados são pseudônimos, e os dados não são anônimos. O horário do pedido não é publicado, só o dia, mas a data e os valores juntos ainda podem permitir a reidentificação por cruzamento.
- **n8n:** roda no computador local e só enquanto ele e o contêiner estão ligados. O painel mostra execuções registradas, não um status ao vivo.
- **Página de consulta ao Snowflake:** exige configuração própria. O filtro analisa só o texto do comando, por isso o papel usado no Snowflake também precisa ser restrito à leitura.
- **Azure e AWS:** são arquiteturas de referência, sem implantação. As páginas separam o fluxo local (**AS-IS**) da proposta em nuvem (**TO-BE**) e têm descrição em texto. Os diagramas ficam fora deste repositório e só aparecem depois da conferência do SHA-256 e da política de revogação.

## Execução e documentação

Requisitos: Python 3.11 a 3.13 e [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run streamlit run app/main.py
```

A aplicação não precisa de chave. Para publicar, exportar para o Power BI ou gerar o mart publicado do dbt, crie uma vez a chave dos códigos direto no `.env`, sem exibi-la:

```bash
python -c "import secrets; open('.env', 'a').write('\nGAP_PSEUDONYMIZATION_KEY=' + secrets.token_hex(32) + '\n')"
```

Guarde uma cópia em um cofre de senhas e não a envie ao repositório. Sem a chave, essas etapas param com erro. Se ela mudar, todos os códigos mudam e as saídas precisam ser geradas de novo.

Para rodar os testes, instale também as dependências de desenvolvimento:

```bash
uv sync --extra dev
uv run pytest
```

- [Camadas locais](docs/architecture/local_data_lake.md)
- [Contratos de dados](docs/data_contracts.md)
- [Escopo público](docs/governance/public_scope.md)

O [Governed AI Foundry](https://github.com/samuelmaia-analytics/governed-ai-foundry) é um projeto separado, com repositório e documentação próprios.

## Autoria e licença

Projeto pessoal de [Samuel Maia](https://github.com/samuelmaia-analytics), desenvolvido com apoio de IA e independente da Avanade e de seus clientes.

O código está sob a licença [CC BY-NC 4.0](LICENSE). Os totais vêm do [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), sob CC BY-NC-SA 4.0, com limpeza, junção e soma.

## English

Inconsistent data can reach executive reports when quality, privacy and publication criteria are handled outside the pipeline. I built the GAP to check these conditions during processing and record the decision before consumption, so technical teams can investigate inconsistencies and understand why data is published or withheld.

This repository contains the Python pipeline with quarantine and reconciliation (`src/`), dbt models with DuckDB (`dbt/`), versioned contracts (`contracts/`), a Publication Gate with approve, review and block decisions, lineage, a Streamlit app (`app/`), an authenticated FastAPI service, a governance assistant that answers with its retrieved sources, a local n8n workflow, an optional read-only Snowflake query page and automated tests. Processing runs locally, and GitHub Actions checks tests, lint, security, policy and publication safety.

Four local n8n executions, on December 29 and 30, 2026, show how the pipeline reacts to bad input. With complete files it finished with all 25 quality checks approved. It stopped when the orders file was missing and when a quality check failed. With 50 defects added on purpose, it set those 50 rows aside in Quarantine and processed the rest. Nothing was published. See the [recorded executions](workflows/n8n/local/evidence/executions.json) and [how to repeat them](workflows/n8n/local/README.md).

Limits of this edition:

- **Data:** the revenue, seller and retention pages use [real Olist totals](data/public/olist_totals_v1.json), with no individual rows and no group smaller than 10. The other pages use a [synthetic sample](docs/operations/synthetic_public_dataset_manifest.md). The full pipeline needs input data that is not distributed here.
- **Snowflake and Fabric:** on December 30, 2026, I loaded the real, public Olist data into both platforms and repeated the calculations, once in each. The totals by month and region and by state matched the [totals file](data/public/olist_totals_v1.json); in Fabric, so did the Power BI measures. The repository has the code and the recorded checks for [Snowflake](sql/snowflake/evidence/olist_evidence.json) and [Fabric](fabric/evidence/olist_evidence.json). The site does not connect to Fabric.
- **Publication Gate:** publishing and the Power BI export run only through `scripts/run_governance_pipeline.py`, after an approved decision in PostgreSQL. Other commands refuse these steps, but Python code that imports the internal functions can still bypass them.
- **Privacy:** published codes are pseudonyms keyed with a secret (HMAC-SHA-256), and the data is not anonymous. Only the order date is published, not the time, but dates and values together may still allow reidentification by matching.
- **n8n:** it runs on a local computer, only while the computer and the container are on. The dashboard shows recorded executions, not a live status.
- **Snowflake query page:** it needs your own configuration. The filter reads only the text of the command, so the Snowflake role must also be limited to reading.
- **Azure and AWS:** reference architectures, not deployments. Each page separates the local workflow (**AS-IS**) from the cloud proposal (**TO-BE**) and has a text description. The diagrams are kept outside this repository and appear only after their SHA-256 and the revocation policy are checked.

To run it, use Python 3.11 to 3.13 and [uv](https://docs.astral.sh/uv/): `uv sync`, then `uv run streamlit run app/main.py`. The app needs no key. Publishing, the Power BI export and the published dbt mart need `GAP_PSEUDONYMIZATION_KEY` in `.env`, created with the command shown above. Run the tests with `uv sync --extra dev` and `uv run pytest`. See the [public scope](docs/governance/public_scope.md) for distribution boundaries.

[Governed AI Foundry](https://github.com/samuelmaia-analytics/governed-ai-foundry) is a separate project with its own repository and documentation.

This is a personal project by Samuel Maia, built with AI support and independent of Avanade and its clients. The code is licensed under [CC BY-NC 4.0](LICENSE). The totals derive from the Brazilian E-Commerce Public Dataset by Olist (CC BY-NC-SA 4.0), cleaned, joined and summed.
