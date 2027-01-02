<h1 align="center">Governed Analytics Platform</h1>

<p align="center"><strong>Um pipeline que registra por que cada dado foi publicado ou retido.</strong></p>

<p align="center"><strong>Português</strong> · <a href="README.en.md">English</a> · <a href="https://governed-analytics-platform.streamlit.app/">Aplicação</a> · <a href="https://www.samuelmaia-analytics.com.br/">Portfólio</a></p>

[![CI](https://github.com/samuelmaia-analytics/governed-analytics-platform-public/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/samuelmaia-analytics/governed-analytics-platform-public/actions/workflows/ci.yml)

Dados inconsistentes podem chegar a relatórios executivos quando qualidade, privacidade e publicação são conferidas fora do pipeline. No GAP, essas verificações fazem parte da execução, e a decisão é gravada antes de qualquer liberação. Assim, equipes técnicas podem investigar por que um dado segue para publicação ou fica retido.

## Como o dado chega à decisão

<picture>
  <source media="(max-width: 640px) and (prefers-color-scheme: light)" srcset="docs/assets/architecture/gap-flow-pt-light-mobile.svg">
  <source media="(max-width: 640px)" srcset="docs/assets/architecture/gap-flow-pt-dark-mobile.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/architecture/gap-flow-pt-light.svg">
  <img src="docs/assets/architecture/gap-flow-pt-dark.svg" alt="Fluxo do GAP em quatro partes: preparar os dados, verificar na mesma execução, decidir por cinco critérios em ordem e liberar ou encerrar sem publicar." width="960">
</picture>

A animação mostra três exemplos ilustrativos, não uma execução ao vivo. O diagrama é gerado por [`gap_flow.py`](docs/assets/architecture/gap_flow.py).

## O que o pipeline garante, e como isso é testado

| Garantia | Como funciona | Teste |
|---|---|---|
| **Sem evidência, não publica** | Se a execução atual não tem resultado de qualidade, o Gate bloqueia, mesmo que exista um resultado antigo em disco. | [`test_missing_current_quality_blocks_even_when_stale_csv_exists`](tests/test_run_governance_pipeline.py) |
| **Privacidade vem antes da publicação** | Os controles rodam sobre os dados candidatos. Uma reprovação impede a etapa `publish`. | [`test_privacy_failure_blocks_publish_before_publish_step`](tests/test_run_governance_pipeline.py) |
| **O bloqueio também fica registrado** | A decisão é gravada no PostgreSQL antes de a execução terminar com erro. | [`test_blocked_decision_is_persisted_before_main_raises`](tests/test_run_governance_pipeline.py) |
| **Power BI não contorna o Gate** | A exportação exige uma publicação aprovada na mesma execução. | [`test_power_bi_export_requires_an_earlier_publish_in_the_same_run`](tests/test_run_governance_pipeline.py) |

**O que ainda não é garantido:** publicar e exportar para o Power BI só funciona por `scripts/run_governance_pipeline.py`, depois de uma decisão aprovada no PostgreSQL, e os outros comandos recusam essas etapas. Mesmo assim, um código Python que importe as funções internas consegue contornar o Gate. Ele protege o fluxo de execução, não substitui o controle de acesso.

<details>
<summary><strong>Por que uma ordem de critérios, e não uma nota única</strong></summary>

Uma nota média pode esconder uma falha: 24 de 25 checagens aprovadas dão 96%, mas a que falhou pode invalidar o relatório. Por isso, qualquer checagem reprovada bloqueia. A nota é gravada com a decisão, mas não decide. O custo é parar mais vezes e exigir investigação.

Se uma checagem parar o fluxo muitas vezes sem afetar o relatório, o caminho é rebaixá-la para alerta, com aprovação registrada. Mudar para uma média voltaria a esconder falhas.

</details>

## O que há neste repositório

| Tema | Onde está |
|---|---|
| Ingestão, transformação, quarentena e reconciliação em Python | [`src/`](src/) |
| Modelos e testes dbt com DuckDB | [`dbt/`](dbt/) |
| Consultas analíticas e estrutura do PostgreSQL | [`sql/`](sql/) |
| Contratos de schema, qualidade, privacidade e publicação | [`contracts/`](contracts/) |
| Publication Gate, que bloqueia, libera com alerta ou libera | [`src/publication_gate.py`](src/publication_gate.py) |
| Códigos publicados com chave secreta (HMAC-SHA-256) | [`src/pseudonymization.py`](src/pseudonymization.py) |
| Linhagem e evidências de execução | [`src/lineage.py`](src/lineage.py) · [`src/publication_provenance/`](src/publication_provenance/) |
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
| 50 defeitos incluídos de propósito nos itens | 50 linhas separadas na quarentena; o restante foi processado |

Nenhuma delas publicou dados: a análise de privacidade recomendou bloquear a publicação das duas que terminaram. Veja o [registro das execuções](workflows/n8n/local/evidence/executions.json) e [como repetir](workflows/n8n/local/README.md).

## Limites desta edição

- **Dados:** receita, vendedores e retenção usam [totais reais do Olist](data/public/olist_totals_v1.json), sem linhas individuais nem grupos com menos de 10 registros. As outras páginas usam uma [amostra sintética](docs/operations/synthetic_public_dataset_manifest.md). O pipeline completo requer arquivos que não são distribuídos aqui.
- **Privacidade:** os códigos publicados são pseudônimos, e os dados não são anônimos. Só o dia do pedido é publicado, mas a data e os valores juntos ainda podem permitir a reidentificação.
- **Snowflake e Fabric:** foi uma carga de teste em cada plataforma, em 30/12/2026, com os dados públicos da Olist. Os totais ficaram iguais aos do GAP, inclusive nas medidas do Power BI. Veja os registros do [Snowflake](sql/snowflake/evidence/olist_evidence.json) e do [Fabric](fabric/evidence/olist_evidence.json). O site não se conecta ao Fabric.
- **Página de consulta ao Snowflake:** exige configuração própria. O filtro lê só o texto do comando, por isso o papel usado também precisa ser restrito à leitura.
- **n8n:** roda só enquanto o computador local e o contêiner estão ligados. O painel mostra execuções registradas, não um status ao vivo.
- **Azure e AWS:** são propostas de arquitetura, sem implantação. As páginas separam o fluxo local (**AS-IS**) da proposta (**TO-BE**). Os diagramas ficam fora deste repositório e só aparecem depois da conferência do SHA-256 e da política de revogação.

## Como executar

Requisitos: Python 3.11 a 3.13 e [uv](https://docs.astral.sh/uv/). A aplicação abre sem chave:

```bash
uv sync
uv run streamlit run app/main.py
```

O [guia de execução](docs/como-executar.md) explica os testes, a chave exigida para publicar e as demonstrações do n8n, do Snowflake e do Fabric.

Outros documentos: [camadas locais](docs/architecture/local_data_lake.md) · [contratos de dados](docs/data_contracts.md) · [escopo público](docs/governance/public_scope.md)

## Autoria e licença

Projeto pessoal de [Samuel Maia](https://github.com/samuelmaia-analytics), independente da Avanade e de seus clientes. O [Governed AI Foundry](https://github.com/samuelmaia-analytics/governed-ai-foundry) é um projeto separado, com repositório próprio.

- **Código e documentos:** [CC BY-NC 4.0](LICENSE).
- **Totais em [`olist_totals_v1.json`](data/public/olist_totals_v1.json):** [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), a mesma licença da base de origem, o [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). Passaram por limpeza, junção e soma.
