"""Offline demonstration of the read-only guard used before Snowflake queries."""

from __future__ import annotations

import streamlit as st

from app.components.snowflake_run import render_snowflake_run
from src.snowflake_connector import read_only_violation

_REASONS_PT = {
    "empty": "Não há comando para avaliar.",
    "unterminated": "Há uma aspa ou um comentário sem fechamento.",
    "multiple_statements": "Há mais de um comando no mesmo envio.",
    "not_a_read_command": "O comando não começa com uma instrução de leitura.",
    "write_keyword": "Há uma instrução de escrita ou de execução dentro da consulta.",
    "system_function": "A consulta chama uma função de sistema do Snowflake.",
}
_REASONS_EN = {
    "empty": "There is no statement to check.",
    "unterminated": "A quote or a comment is not closed.",
    "multiple_statements": "There is more than one statement in the same request.",
    "not_a_read_command": "The statement does not start with a read command.",
    "write_keyword": "There is a write or execution command inside the query.",
    "system_function": "The query calls a Snowflake system function.",
}
# Portuguese label, English label, SQL.
EXAMPLES: tuple[tuple[str, str, str], ...] = (
    (
        "Consulta de leitura",
        "Read query",
        "SELECT order_status, COUNT(*) AS orders\nFROM fact_orders\nGROUP BY order_status",
    ),
    (
        "Escrita atrás de um comentário",
        "Write behind a comment",
        "/* relatório mensal */ DROP TABLE fact_orders",
    ),
    (
        "Dois comandos juntos",
        "Two statements together",
        "SELECT 1; DELETE FROM fact_orders",
    ),
    (
        "Mudança de permissão",
        "Permission change",
        "GRANT ROLE accountadmin TO USER visitor",
    ),
    (
        "Palavra de escrita em um texto",
        "Write word inside a text",
        "SELECT COUNT(*) FROM audit_log\nWHERE action = 'DROP TABLE'",
    ),
)
_ROLE_SQL = """CREATE ROLE gap_reader;
GRANT USAGE ON WAREHOUSE <warehouse> TO ROLE gap_reader;
GRANT USAGE ON DATABASE <database> TO ROLE gap_reader;
GRANT USAGE ON SCHEMA <database>.<schema> TO ROLE gap_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA <database>.<schema> TO ROLE gap_reader;"""


def render_snowflake_demo(is_en: bool) -> None:
    st.markdown(
        "The project can query Snowflake, but it accepts only read statements. See the test "
        "on a real account and try the check that runs before any connection."
        if is_en
        else "O projeto consegue consultar o Snowflake, mas só aceita comandos de leitura. "
        "Veja o teste em uma conta real e experimente a verificação que roda antes de "
        "qualquer conexão."
    )
    render_snowflake_run(is_en)
    st.header("Would this query run?" if is_en else "Esta consulta seria executada?")
    # The language is part of the key: otherwise the old label stays after a switch.
    selected = st.selectbox(
        "Example" if is_en else "Exemplo",
        range(len(EXAMPLES)),
        format_func=lambda index: EXAMPLES[index][1 if is_en else 0],
        key="snowflake_example_en" if is_en else "snowflake_example_pt",
    )
    index = selected or 0
    # One key per example, so each one opens with its own text.
    sql = st.text_area(
        "SQL (you can edit it)" if is_en else "SQL (você pode editar)",
        value=EXAMPLES[index][2],
        height=120,
        max_chars=2_000,
        key=f"snowflake_sql_{index}",
    )
    reason = read_only_violation(sql or "")
    if reason is None:
        st.success(
            "Accepted. It would go to Snowflake with the permissions of the configured role."
            if is_en
            else "Aceita. Ela seguiria para o Snowflake com as permissões da role configurada.",
            icon=":material/check_circle:",
        )
    else:
        explanation = (_REASONS_EN if is_en else _REASONS_PT)[reason]
        st.error(
            f"Blocked before the connection. {explanation}"
            if is_en
            else f"Bloqueada antes da conexão. {explanation}",
            icon=":material/block:",
        )
    st.caption(
        "The check runs here, in the application. This page has no Snowflake account and "
        "sends the query nowhere."
        if is_en
        else "A verificação roda aqui, na aplicação. Esta página não tem conta no Snowflake "
        "e não envia a consulta a nenhum lugar."
    )

    st.header("Three layers of protection" if is_en else "Três camadas de proteção")
    layers = (
        (
            (
                "1. Access",
                "The API requires a token. Credentials come from the environment and "
                "never appear on the screen.",
            ),
            (
                "2. Statement",
                "Only one read statement per request. What the check does not recognize "
                "is blocked.",
            ),
            (
                "3. Role in Snowflake",
                "It is the final authority. The check reads text and does not know what a "
                "function does, so the role must have read access only.",
            ),
        )
        if is_en
        else (
            (
                "1. Acesso",
                "A API exige um token. As credenciais vêm do ambiente e nunca aparecem "
                "na tela.",
            ),
            (
                "2. Comando",
                "Só um comando de leitura por envio. O que a verificação não reconhece "
                "é bloqueado.",
            ),
            (
                "3. Role no Snowflake",
                "É a autoridade final. A verificação lê o texto e não sabe o que uma "
                "função faz, por isso a role deve ter só leitura.",
            ),
        )
    )
    for column, (title, text) in zip(st.columns(len(layers)), layers, strict=True):
        with column:
            st.markdown(f"**{title}**")
            st.write(text)
    with st.expander(
        "Read-only role for Snowflake" if is_en else "Role só de leitura no Snowflake"
    ):
        st.code(_ROLE_SQL, language="sql")
        st.caption(
            "The dashboard role of the trial account followed this model."
            if is_en
            else "A role do painel na conta de avaliação seguiu este modelo."
        )
    st.markdown(
        "**What is proven.** The connector loaded and read real data in a trial account, in "
        "the recorded run above. The API and the check have automated tests with a simulated "
        "connection. This site does not connect to Snowflake, and there is no production use."
        if is_en
        else "**O que está comprovado.** O conector carregou e leu dados reais em uma conta de "
        "avaliação, na execução registrada acima. A API e a verificação têm testes "
        "automáticos com conexão simulada. Este site não se conecta ao Snowflake, e não há "
        "uso em produção."
    )
