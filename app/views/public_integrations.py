"""Documented capabilities exposed by the public visitor profile."""

from __future__ import annotations

import streamlit as st

from app.components.n8n_executions import render_recorded_executions
from app.components.snowflake_demo import render_snowflake_demo
from app.components.ui import PUBLIC_REPOSITORY
from app.i18n import LOCALE_EN_US, Locale


def render_public_automation(locale: Locale) -> None:
    is_en = locale == LOCALE_EN_US
    st.title("Automation and orchestration" if is_en else "Automação e Orquestração")
    st.markdown(
        "n8n runs the governed pipeline in a fixed order and stops when a file is missing "
        "or the data fails the quality checks. Invalid rows go to Quarantine. "
        "Four local executions, from December 29 and 30, "
        "2026, show this with the public Olist data."
        if is_en
        else "O n8n executa o pipeline governado em uma ordem fixa e o interrompe quando "
        "falta um arquivo ou quando os dados reprovam nas checagens de qualidade. "
        "As linhas inválidas vão para a Quarantine. Quatro execuções "
        "locais, de 29 e 30/12/2026, mostram isso com os dados públicos do Olist."
    )
    render_recorded_executions(locale)
    with st.expander(
        "Reference template in the repository"
        if is_en
        else "Modelo de referência no repositório",
        key="n8n_template",
    ):
        _render_reference_template(is_en)


def _render_reference_template(is_en: bool) -> None:
    st.write(
        "The local workflow came from this template, which also plans success and "
        "error alerts."
        if is_en
        else "O fluxo local partiu deste modelo, que também prevê alertas de sucesso "
        "e de erro."
    )
    steps = (
        (
            (
                "1. Schedule and input",
                "Every 24 h the template sets execution metadata and checks the configured input.",
            ),
            (
                "2. Validation and documentation",
                "Python runs quality checks, LGPD classification and risk scoring, then generates governance reports in the controlled checkout.",
            ),
            (
                "3. Logs and alerts",
                "Success registers the execution and sends a configured Discord notification. The error workflow extracts failure metadata, registers the error and sends its own alert.",
            ),
        )
        if is_en
        else (
            (
                "1. Agendamento e origem",
                "A cada 24 h, o template prepara os metadados e verifica a origem configurada.",
            ),
            (
                "2. Validação e documentação",
                "O Python executa checks de qualidade, classificação LGPD e cálculo de risco, depois gera relatórios de governança no checkout controlado.",
            ),
            (
                "3. Logs e alertas",
                "No sucesso, registra a execução e envia o alerta configurado no Discord. O fluxo de erro extrai metadados da falha, registra o erro e envia seu próprio alerta.",
            ),
        )
    )
    for column, (label, description) in zip(st.columns(3), steps, strict=True):
        with column, st.container(border=True):
            st.markdown(f"**{label}**")
            st.write(description)
    st.info(
        "These templates declare no retry queue or webhook. Execution, logs and alerts require a controlled n8n environment."
        if is_en
        else "Os templates não configuram fila, retentativas ou webhook. Execução, logs e alertas exigem um ambiente n8n controlado."
    )
    st.link_button(
        "Template documentation" if is_en else "Documentação dos templates",
        f"{PUBLIC_REPOSITORY}/tree/main/workflows/n8n",
    )


def render_public_snowflake(locale: Locale) -> None:
    is_en = locale == LOCALE_EN_US
    st.title("Snowflake Integration" if is_en else "Integração Snowflake")
    render_snowflake_demo(is_en)
