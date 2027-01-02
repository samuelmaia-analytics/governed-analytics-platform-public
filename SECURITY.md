# Segurança

[English](SECURITY.en.md)

Projeto pessoal de portfólio. As correções são feitas só na versão atual da `main`.

## Como avisar sobre uma falha

Use o [aviso privado do GitHub](https://github.com/samuelmaia-analytics/governed-analytics-platform-public/security/advisories/new). Não abra uma issue pública.

Conte qual arquivo ou função é afetado, como repetir o problema e o que ele permite fazer. Não envie senhas, tokens nem dados pessoais reais. Não há prazo garantido de resposta nem recompensa.

## O que já protege o projeto

- **Mudanças na `main`:** só por pull request, com testes, lint, segurança, política e publicação aprovados. Force push e exclusão da branch são bloqueados.
- **Segredos e bibliotecas:** cada pull request passa pelo Gitleaks e pelo `pip-audit` ([`security_check.py`](scripts/security_check.py)).
- **API:** exige token Bearer. Sem o token configurado no servidor, as rotas protegidas não respondem ([testes](tests/test_api.py)).
- **Identificadores:** os códigos publicados usam HMAC-SHA-256 e não podem ser refeitos sem a chave ([testes](tests/test_pseudonymization.py)).
- **Origem do código:** a cada mudança na `main`, o GitHub assina a origem do pacote de código e a lista das bibliotecas (SBOM). Só um job pode assinar, e ele não instala nada ([`source-attestation.yml`](.github/workflows/source-attestation.yml)).
- **No GitHub:** CodeQL, busca de segredos com bloqueio no envio e alertas de bibliotecas vulneráveis estão ligados.

## Como conferir a origem

Com Git e [GitHub CLI](https://cli.github.com/) autenticado, refaça o pacote e confira as duas assinaturas:

```bash
git clone https://github.com/samuelmaia-analytics/governed-analytics-platform-public
cd governed-analytics-platform-public
git -c core.autocrlf=false archive --format=tar --output=gap-source.tar HEAD
gh attestation verify gap-source.tar --repo samuelmaia-analytics/governed-analytics-platform-public
gh attestation verify gap-source.tar --repo samuelmaia-analytics/governed-analytics-platform-public --predicate-type https://cyclonedx.org/bom
```

O primeiro `verify` confirma a origem, e o segundo, a lista de bibliotecas. Logo após um merge, a assinatura leva alguns minutos.

## Limites conhecidos

- Um código Python que importe as funções internas consegue contornar o Publication Gate. Ele protege o fluxo, não substitui o controle de acesso.
- Os dados publicados são pseudonimizados, não anônimos. Data e valores juntos ainda podem permitir a reidentificação.
- O filtro da consulta ao Snowflake lê só o texto do comando. O papel usado também precisa ser restrito à leitura.
- A assinatura mostra de onde o código veio, não que ele está livre de falhas. Ela cobre o código deste repositório, não a demonstração no ar. A lista cobre as bibliotecas do `requirements.txt`, não as de desenvolvimento.

Conferido em 02/01/2027.
