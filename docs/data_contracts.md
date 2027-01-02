# Contratos de dados

Os contratos em YAML registram o que se espera de cada camada em schema, qualidade, privacidade e publicação. Eles foram feitos para esta demonstração e complementam os contratos usados pelo pipeline.

## Contratos

| Contrato | Camada | Finalidade |
| --- | --- | --- |
| `contracts/raw_orders_contract.yml` | Bronze | Define expectativas mínimas para os pedidos brutos preservados. |
| `contracts/silver_orders_contract.yml` | Silver | Define padronização, tipos e regras de qualidade para os pedidos limpos. |
| `contracts/gold_fact_orders_contract.yml` | Gold | Define a tabela fato governada para consumo analítico. |
| `contracts/customer_privacy_contract.yml` | Governança | Define controles de LGPD para identificadores e atributos de clientes. |

## Campos principais

Cada contrato inclui:

- `dataset`, `layer`, `owner` e `description`;
- `primary_key` e `refresh_frequency`;
- `columns`, com tipo, nulabilidade e unicidade;
- seções próprias de `data_types`, `nullable` e `uniqueness`;
- `quality_rules`, para a validação operacional;
- `privacy` e `lgpd_classification`, para a governança de LGPD;
- `publication_policy` e `publication`, para os limites de publicação.

## Como usar em uma revisão técnica

Os contratos ajudam a responder:

- quais campos são obrigatórios;
- quais campos podem ser publicados;
- quais regras bloqueiam a promoção;
- como qualidade e LGPD influenciam o Publication Gate;
- quem responde por cada camada.

Antes de promover um conjunto de dados, compare o contrato com os dados gerados, os registros de qualidade e a decisão gravada pelo Publication Gate.
