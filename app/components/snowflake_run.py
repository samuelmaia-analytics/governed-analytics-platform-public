"""Recorded load of the real Olist data into a Snowflake trial account.

The values are kept here because the public profile does not read files. A test
compares them with sql/snowflake/evidence/olist_evidence.json.
"""

from __future__ import annotations

from datetime import UTC, datetime

import streamlit as st

from app.components.recorded_run import (
    RecordedCheck,
    format_day,
    format_number,
    render_checks,
    render_metrics,
    render_source,
)

RECORDED_AT = datetime(2026, 12, 30, 20, 41, 23, tzinfo=UTC)
ROWS = {"orders": 99_441, "order_items": 112_650, "customers": 99_441}
GROUPS = {"monthly_region": 100, "customer_state": 27}
VALUES_PER_GROUP = 5  # Orders, items, GMV, evaluated deliveries and late deliveries.
# Read in the account after the run, with SHOW RESOURCE MONITORS. It covers the setup and
# every test on this warehouse, and the evidence file does not have it.
CREDITS_USED, CREDIT_LIMIT = 0.07, 2
CHECKS = (
    RecordedCheck(
        "Files sent and loaded", 8_869,
        "Os 3 arquivos foram enviados e carregados",
        "The 3 files were sent and loaded",
    ),
    RecordedCheck(
        "Loaded rows match the files", 415,
        "As linhas carregadas são as mesmas dos arquivos",
        "The loaded rows are the same as in the files",
    ),
    RecordedCheck(
        "Rules and totals ran in Snowflake", 6_332,
        "As regras e os totais rodaram em SQL, em 7 tabelas",
        "The rules and totals ran in SQL, in 7 tables",
    ),
    RecordedCheck(
        "Every item is in the result or in the Quarantine", 388,
        "Nenhum item se perdeu: 112.650 no resultado e 0 na Quarantine",
        "No item was lost: 112,650 in the result and 0 in the Quarantine",
    ),
    RecordedCheck(
        "Every value of monthly_region matches the approved totals", 230,
        "Os totais de cada mês e região são iguais aos aprovados",
        "The totals of each month and region match the approved ones",
    ),
    RecordedCheck(
        "Every value of customer_state matches the approved totals", 201,
        "Os totais de cada estado são iguais aos aprovados",
        "The totals of each state match the approved ones",
    ),
    RecordedCheck(
        "Reader cannot see individual rows", 110,
        "A role do painel não acessa linhas individuais (erro 2003)",
        "The dashboard role cannot access individual rows (error 2003)",
    ),
    RecordedCheck(
        "Reader cannot change the totals", 100,
        "A role do painel não altera os totais (erro 3001)",
        "The dashboard role cannot change the totals (error 3001)",
    ),
)


def render_snowflake_run(is_en: bool) -> None:
    day = format_day(RECORDED_AT, is_en)
    st.header(
        "Tested with real data on Snowflake" if is_en else "Testado com dados reais no Snowflake"
    )
    st.markdown(
        "The public Olist orders went to a trial account. Snowflake applied the rules of "
        "the project in SQL and reached the same totals that the project computes on its "
        "own, with pandas and DuckDB."
        if is_en
        else "Os pedidos públicos do Olist foram para uma conta de avaliação. O Snowflake "
        "aplicou as regras do projeto em SQL e chegou aos mesmos totais que o projeto "
        "calcula por outro caminho, com pandas e DuckDB."
    )
    compared = sum(GROUPS.values()) * VALUES_PER_GROUP
    seconds = (CHECKS[0].duration_ms + CHECKS[2].duration_ms) / 1000
    metrics = (
        ("Rows loaded" if is_en else "Linhas carregadas", format_number(sum(ROWS.values()), is_en)),
        (
            "Totals that match" if is_en else "Totais iguais",
            f"{compared} of {compared}" if is_en else f"{compared} de {compared}",
        ),
        ("Load and rules" if is_en else "Carga e regras", f"{format_number(seconds, is_en, 1)} s"),
        (
            "Credits used" if is_en else "Créditos usados",
            f"{format_number(CREDITS_USED, is_en, 2)} of {CREDIT_LIMIT}"
            if is_en
            else f"{format_number(CREDITS_USED, is_en, 2)} de {CREDIT_LIMIT}",
        ),
    )
    render_metrics(metrics)
    render_checks(CHECKS, is_en)
    st.caption(
        f"Run on {day} (Brasília time). The times include the network between a personal "
        "computer and the account, so they do not measure Snowflake performance. The credits "
        "cover the setup and all the tests, as shown by the account right after the run."
        if is_en
        else f"Execução de {day} (horário de Brasília). Os tempos incluem a rede entre um "
        "computador pessoal e a conta, por isso não medem o desempenho do Snowflake. Os "
        "créditos somam a preparação e todos os testes, conforme a conta logo após a execução."
    )
    with st.expander("How the data was protected" if is_en else "Como os dados foram protegidos"):
        st.markdown(
            "- **Less data:** 3 of the 9 files, without city, postal code, reviews or the "
            "identifier shared by a customer's orders.\n"
            "- **Two identities:** one loads and transforms; the other, used by the "
            "application, reads the totals only. Both sign in with a key, not a password.\n"
            "- **Spending limit:** a monitor disables the warehouse at 2 credits.\n"
            "- **Quarantine:** an invalid row is set aside with its reason. These files "
            "had none; automated tests cover rows with errors."
            if is_en
            else "- **Menos dados:** 3 dos 9 arquivos, sem cidade, CEP, avaliações ou o "
            "código que liga os pedidos de um mesmo cliente.\n"
            "- **Duas identidades:** uma carrega e transforma; a outra, usada pela "
            "aplicação, só lê os totais. As duas entram com chave, sem senha.\n"
            "- **Limite de gasto:** um monitor desativa o warehouse ao atingir 2 créditos.\n"
            "- **Quarantine:** a linha inválida é isolada com o motivo. Estes arquivos não "
            "tinham nenhuma; testes automáticos cobrem linhas com erro."
        )
    render_source(is_en)
