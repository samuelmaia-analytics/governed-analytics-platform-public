# Camadas do data lake local

O GAP organiza os arquivos em camadas de pastas locais. Elas simulam os controles de promoção de um data lake; não há plataforma de nuvem por trás desta demonstração.

O contrato das camadas está em `config/data_lake_layers.yml`, e o código o consulta por `src.data_lake_layers`.

## Pastas de cada camada

| Camada | Pastas | Para que serve |
| --- | --- | --- |
| Bronze | `data/raw/landing/`, `data/external/` | Preservar os arquivos como vieram da origem e as amostras externas. |
| Silver | `data/standardized/`, `data/staging/` | Guardar dados padronizados e prontos para validação. |
| Gold | `data/curated/`, `data/published/` | Guardar tabelas analíticas governadas, recortes semânticos, evidências de publicação e saídas seguras para o Streamlit. |
| Quarentena | `data/quarantine/` | Isolar registros rejeitados, extratos reprovados na validação e candidatos inseguros para publicação. |

## Regras de promoção

1. De Bronze para Silver, o dado passa pelo código de ingestão ou padronização.
2. De Silver para Gold, são exigidas evidências de qualidade, schema e LGPD.
3. De Gold para a área publicada, é exigida uma decisão do Publication Gate.
4. Dados em quarentena não podem ser usados pelo Streamlit nem pelas saídas publicadas.

## Limite

A estrutura é local e serve para demonstrar os controles de governança. Ela não representa um serviço de data lake em operação.
