# Como executar o GAP

[English](how-to-run.md) · [Voltar ao README](../README.md)

Requisitos: Python 3.11 a 3.13 e [uv](https://docs.astral.sh/uv/). Execute os comandos na raiz do projeto.

## Aplicação

```bash
uv sync
uv run streamlit run app/main.py
```

Não precisa de chave nem dos arquivos da Olist.

## Testes

```bash
uv sync --extra dev
uv run pytest
```

Os testes usam dados sintéticos.

## Chave para publicar

Só é necessária para publicar, exportar para o Power BI ou gerar o mart publicado do dbt. Crie uma vez, direto no `.env`, sem exibi-la:

```bash
uv run python -c "import secrets; open('.env', 'a').write('\nGAP_PSEUDONYMIZATION_KEY=' + secrets.token_hex(32) + '\n')"
```

- Guarde uma cópia em um cofre de senhas e não a envie ao repositório.
- Sem a chave, essas etapas param com erro.
- Se a chave mudar, todos os códigos mudam, e as saídas precisam ser geradas de novo.

O pipeline completo também requer os arquivos da Olist, que não são distribuídos aqui.

## Demonstrações em outras ferramentas

Os três guias estão em inglês.

| Ferramenta | Guia | O que é preciso |
|---|---|---|
| n8n | [Fluxo local](../workflows/n8n/local/README.md) | Docker e os arquivos da Olist |
| Snowflake | [Carga de teste](../sql/snowflake/README.md) | Conta própria de avaliação |
| Microsoft Fabric | [Carga de teste](../fabric/README.md) | Capacidade própria, que pode ter custo |
