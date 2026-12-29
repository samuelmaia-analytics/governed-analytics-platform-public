"""Recorded executions of the local n8n demonstration.

The values are kept here because the public profile does not read files. A test
compares them with workflows/n8n/local/evidence/executions.json.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone

import streamlit as st

from app.components.ui import PUBLIC_REPOSITORY
from app.i18n import LOCALE_EN_US, Locale

_BRASILIA = timezone(timedelta(hours=-3))


@dataclass(frozen=True)
class RecordedExecution:
    started_at: datetime
    duration_ms: int
    succeeded: bool
    last_step: str
    scenario_pt: str
    scenario_en: str
    outcome_pt: str
    outcome_en: str


RECORDED_EXECUTIONS = (
    RecordedExecution(
        datetime(2026, 12, 29, 22, 3, 6, 535000, tzinfo=UTC),
        27_775,
        True,
        "Register Execution Log",
        "Dados completos",
        "Complete data",
        "Concluída: 25 de 25 checagens de qualidade aprovadas",
        "Completed: 25 of 25 quality checks passed",
    ),
    RecordedExecution(
        datetime(2026, 12, 29, 22, 3, 30, 926000, tzinfo=UTC),
        15,
        False,
        "Check Input Files",
        "Arquivo de pedidos ausente",
        "Orders file missing",
        "Interrompida na verificação dos arquivos",
        "Stopped at the file check",
    ),
    RecordedExecution(
        datetime(2026, 12, 29, 22, 4, 6, 379000, tzinfo=UTC),
        11_882,
        False,
        "Stop on Quality Failure",
        "Avaliações incompletas",
        "Incomplete reviews",
        "Interrompida: 1 de 25 checagens de qualidade reprovada",
        "Stopped: 1 of 25 quality checks failed",
    ),
)


def _duration(milliseconds: int, is_en: bool) -> str:
    if milliseconds < 1_000:
        return f"{milliseconds} ms"
    seconds = f"{milliseconds / 1_000:.1f} s"
    return seconds if is_en else seconds.replace(".", ",")


def execution_details(execution: RecordedExecution, locale: Locale) -> str:
    is_en = locale == LOCALE_EN_US
    start = execution.started_at.astimezone(_BRASILIA)
    date = start.strftime("%Y-%m-%d %H:%M" if is_en else "%d/%m/%Y %H:%M")
    return f"{_duration(execution.duration_ms, is_en)} · {date} (Brasília)"


def render_recorded_executions(locale: Locale) -> None:
    is_en = locale == LOCALE_EN_US
    st.subheader("Recorded executions" if is_en else "Execuções registradas")
    st.write(
        "On December 29, 2026, the n8n scheduler started the local workflow three "
        "times on a personal computer, with the public Olist files. This is a record, "
        "not a live status: this page does not start or monitor executions."
        if is_en
        else "Em 29/12/2026, o agendador do n8n iniciou o fluxo local três vezes em um "
        "computador pessoal, com os arquivos públicos do Olist. Este é um registro, "
        "não um status ao vivo: esta página não inicia nem monitora execuções."
    )
    columns = st.columns(len(RECORDED_EXECUTIONS))
    for column, execution in zip(columns, RECORDED_EXECUTIONS, strict=True):
        with column, st.container(border=True):
            scenario = execution.scenario_en if is_en else execution.scenario_pt
            st.markdown(f"**{scenario}**")
            st.write(execution.outcome_en if is_en else execution.outcome_pt)
            st.caption(execution_details(execution, locale))
    files, build, quality, governance, log, missing, failed = (
        (
            "Check files",
            "Build table",
            "Check quality",
            "LGPD, risk\\nand documents",
            "Record success",
            "Missing file:\\nstops and records",
            "Failed quality:\\nstops and records",
        )
        if is_en
        else (
            "Verificar arquivos",
            "Montar tabela",
            "Checar qualidade",
            "LGPD, risco\\ne documentos",
            "Registrar sucesso",
            "Arquivo ausente:\\npara e registra",
            "Qualidade reprovada:\\npara e registra",
        )
    )
    st.graphviz_chart(
        f'''
        digraph {{
            node [shape=box, style=rounded];
            files [label="{files}"];
            build [label="{build}"];
            quality [label="{quality}"];
            governance [label="{governance}"];
            log [label="{log}"];
            missing [label="{missing}", style="rounded,dashed"];
            failed [label="{failed}", style="rounded,dashed"];
            files -> build -> quality -> governance -> log;
            files -> missing [style=dashed];
            quality -> failed [style=dashed];
        }}
        ''',
        alt=(
            "Local workflow: files, table, quality, governance and log, with stops "
            "for a missing file and for failed quality"
            if is_en
            else "Fluxo local: arquivos, tabela, qualidade, governança e registro, com "
            "paradas por arquivo ausente e por qualidade reprovada"
        ),
    )
    st.link_button(
        "Guide, images and evidence" if is_en else "Guia, imagens e evidências",
        f"{PUBLIC_REPOSITORY}/tree/main/workflows/n8n/local",
    )
