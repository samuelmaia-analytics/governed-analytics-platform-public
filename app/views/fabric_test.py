"""Recorded load of the real Olist data into Microsoft Fabric.

The values are kept here because the public profile does not read files. A test
compares them with fabric/evidence/olist_evidence.json and fabric/measures.dax.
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

RECORDED_AT = datetime(2026, 12, 30, 22, 54, 34, tzinfo=UTC)
ROWS = {"orders": 99_441, "order_items": 112_650, "customers": 99_441}
GROUPS = {"monthly_region": 100, "customer_state": 27}
VALUES_PER_GROUP = 5  # Orders, items, GMV, evaluated deliveries and late deliveries.
MEASURES = (
    "Total orders = SUM ( monthly_region[orders] )",
    "Total GMV = SUM ( monthly_region[gmv] )",
    "Late rate = DIVIDE ( SUM ( monthly_region[late] ), SUM ( monthly_region[evaluable] ) )",
)
CHECKS = (
    RecordedCheck(
        "Loaded rows match the files", 64_424,
        "As linhas carregadas no Lakehouse são as mesmas dos arquivos",
        "The rows loaded into the Lakehouse are the same as in the files",
    ),
    RecordedCheck(
        "Rules and totals ran in Fabric", 52_757,
        "As regras e os totais rodaram em Spark SQL, em 7 tabelas",
        "The rules and totals ran in Spark SQL, in 7 tables",
    ),
    RecordedCheck(
        "Every item is in the result or in the Quarantine", 1_049,
        "Nenhum item se perdeu: 112.650 no resultado e 0 na Quarantine",
        "No item was lost: 112,650 in the result and 0 in the Quarantine",
    ),
    RecordedCheck(
        "Every value of monthly_region matches the approved totals", 550,
        "Os totais de cada mês e região são iguais aos aprovados",
        "The totals of each month and region match the approved ones",
    ),
    RecordedCheck(
        "Every value of customer_state matches the approved totals", 501,
        "Os totais de cada estado são iguais aos aprovados",
        "The totals of each state match the approved ones",
    ),
    RecordedCheck(
        "Power BI measures match the approved totals", 16_712,
        "As 3 medidas do Power BI são iguais aos totais aprovados",
        "The 3 Power BI measures match the approved totals",
    ),
)


def render_fabric_test(is_en: bool) -> None:
    st.title("Microsoft Fabric")
    st.markdown(
        "The public Olist orders were loaded into a Lakehouse. Fabric applied the rules of "
        "the project in Spark SQL, and a Power BI model read the result. The totals are the "
        "same ones that the project computes on its own, with pandas and DuckDB."
        if is_en
        else "Os pedidos públicos do Olist foram carregados em um Lakehouse. O Fabric aplicou "
        "as regras do projeto em Spark SQL, e um modelo do Power BI leu o resultado. Os "
        "totais são os mesmos que o projeto calcula por outro caminho, com pandas e DuckDB."
    )
    st.info(
        "This was a one-time test, with no production use. The environment was deleted "
        "afterwards, and the site does not connect to Fabric."
        if is_en
        else "Foi um teste único, sem uso em produção. O ambiente foi excluído depois, e o "
        "site não se conecta ao Fabric."
    )
    compared = sum(GROUPS.values()) * VALUES_PER_GROUP
    seconds = (CHECKS[0].duration_ms + CHECKS[1].duration_ms) / 1000
    of = "of" if is_en else "de"
    render_metrics(
        (
            (
                "Rows loaded" if is_en else "Linhas carregadas",
                format_number(sum(ROWS.values()), is_en),
            ),
            ("Totals that match" if is_en else "Totais iguais", f"{compared} {of} {compared}"),
            (
                "Power BI measures" if is_en else "Medidas do Power BI",
                f"{len(MEASURES)} {of} {len(MEASURES)}",
            ),
            ("Load and rules" if is_en else "Carga e regras", f"{format_number(seconds, is_en, 1)} s"),
        )
    )
    render_checks(CHECKS, is_en)
    day = format_day(RECORDED_AT, is_en)
    st.caption(
        f"Run on {day} (Brasília time), on a temporary F4 capacity. It is a single run on a "
        "small capacity, so the times do not measure Fabric performance."
        if is_en
        else f"Execução de {day} (horário de Brasília), em uma capacidade F4 temporária. É uma "
        "única execução em uma capacidade pequena, por isso os tempos não medem o "
        "desempenho do Fabric."
    )

    st.header("Path of the data" if is_en else "Caminho dos dados")
    st.markdown(
        "1. **Files:** 3 CSV files and the approved totals go to the Lakehouse. The notebook "
        "stops if a file is missing or if the totals are not the approved ones.\n"
        "2. **Raw tables:** everything enters as text, so an invalid value reaches the rules "
        "instead of breaking the load.\n"
        "3. **Rules in Spark SQL:** valid items go on; invalid ones go to the Quarantine, "
        "with the reason.\n"
        "4. **Totals:** two tables, by month and region and by state.\n"
        "5. **Power BI:** a Direct Lake model reads only these two tables."
        if is_en
        else "1. **Arquivos:** 3 CSVs e os totais aprovados vão para o Lakehouse. O notebook "
        "para se faltar um arquivo ou se os totais não forem os aprovados.\n"
        "2. **Tabelas brutas:** tudo entra como texto, para um valor inválido chegar às "
        "regras em vez de interromper a carga.\n"
        "3. **Regras em Spark SQL:** os itens válidos seguem; os inválidos vão para a "
        "Quarantine, com o motivo.\n"
        "4. **Totais:** duas tabelas, por mês e região e por estado.\n"
        "5. **Power BI:** um modelo Direct Lake lê só essas duas tabelas."
    )
    st.caption(
        "The SQL is the same file used in the Snowflake test. Only the table names and the "
        "text type are adapted to Spark."
        if is_en
        else "O SQL é o mesmo arquivo usado no teste do Snowflake. Só os nomes das tabelas e o "
        "tipo de texto são adaptados ao Spark."
    )
    with st.expander("Power BI measures (DAX)" if is_en else "Medidas do Power BI (DAX)"):
        st.code("\n".join(MEASURES), language=None)
        st.markdown(
            "The late rate divides the sums. Averaging the rates of each region would give "
            "the same weight to regions with few and with many orders."
            if is_en
            else "A taxa de atraso divide as somas. A média das taxas de cada região daria o "
            "mesmo peso a regiões com poucos e com muitos pedidos."
        )
    with st.expander(
        "Data protection, cost and limits" if is_en else "Proteção dos dados, custo e limites"
    ):
        st.markdown(
            "- **Less data:** 3 of the 9 files, without city, postal code, reviews or the "
            "identifier shared by a customer's orders.\n"
            "- **No individual rows in Power BI:** the model has the totals only.\n"
            "- **Cost:** the capacity used the credit of an Azure free account, without "
            "overage, and was deleted after the test.\n"
            "- **Not tested:** access by role, scheduled or incremental loads and use by "
            "several people at once. These files had no invalid rows; automated tests "
            "cover rows with errors."
            if is_en
            else "- **Menos dados:** 3 dos 9 arquivos, sem cidade, CEP, avaliações ou o "
            "código que liga os pedidos de um mesmo cliente.\n"
            "- **Sem linhas individuais no Power BI:** o modelo só tem os totais.\n"
            "- **Custo:** a capacidade usou o crédito de uma conta gratuita do Azure, sem "
            "excedente, e foi excluída depois do teste.\n"
            "- **Não testado:** acesso por perfil, carga agendada ou incremental e uso por "
            "várias pessoas ao mesmo tempo. Estes arquivos não tinham linhas inválidas; "
            "testes automáticos cobrem linhas com erro."
        )
    render_source(is_en)
