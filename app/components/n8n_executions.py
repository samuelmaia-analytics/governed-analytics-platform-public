"""Recorded executions of the local n8n demonstration.

The values are kept here because the public profile does not read files. A test
compares them with workflows/n8n/local/evidence/executions.json.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone

import streamlit as st

from app.components.n8n_diagram import StepRun, legend, workflow_svg
from app.i18n import LOCALE_EN_US, Locale

PUBLIC_REPOSITORY = (
    "https://github.com/samuelmaia-analytics/governed-analytics-platform-public"
)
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
    reading_pt: str
    reading_en: str
    steps: tuple[StepRun, ...]
    # Rows set aside during the build. None: the build did not run.
    quarantined_rows: int | None = None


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
        "A tabela passou nas 25 checagens. O fluxo classificou as colunas pela LGPD, "
        "calculou o risco e gerou os documentos. O risco ficou em 86 (alto), com "
        "recomendação de bloquear a publicação, o esperado para dados por item vendido.",
        "The table passed all 25 checks. The workflow classified the columns under LGPD, "
        "scored the risk and created the documents. The risk score was 86 (high), with a "
        "recommendation to block publication, as expected for item-level data.",
        (
            StepRun("Schedule Trigger", 1),
            StepRun("Check Input Files", 9),
            StepRun("Build Analytical Table", 20_953),
            StepRun("Run Data Quality Checks", 493),
            StepRun("Quality Approved?", 5),
            StepRun("Run LGPD Classification", 1_925),
            StepRun("Run Privacy Risk Scoring", 1_857),
            StepRun("Generate Governance Docs", 2_472),
            StepRun("Register Execution Log", 55),
        ),
        quarantined_rows=0,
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
        "Faltava o arquivo de pedidos. O fluxo parou antes de montar a tabela e "
        "registrou o erro.",
        "The orders file was missing. The workflow stopped before building the table "
        "and recorded the error.",
        (
            StepRun("Schedule Trigger", 0),
            StepRun("Check Input Files", 8, succeeded=False),
        ),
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
        "O arquivo de avaliações tinha só 1.000 linhas. A tabela foi montada, mas a "
        "checagem de notas ausentes reprovou. O fluxo parou antes da classificação e "
        "registrou o erro.",
        "The reviews file had only 1,000 rows. The table was built, but the check for "
        "missing scores failed. The workflow stopped before the classification and "
        "recorded the error.",
        (
            StepRun("Schedule Trigger", 0),
            StepRun("Check Input Files", 11),
            StepRun("Build Analytical Table", 11_345),
            StepRun("Run Data Quality Checks", 516),
            StepRun("Quality Approved?", 4),
            StepRun("Stop on Quality Failure", 1, succeeded=False),
        ),
        quarantined_rows=0,
    ),
    RecordedExecution(
        datetime(2026, 12, 30, 14, 48, 24, 785000, tzinfo=UTC),
        28_078,
        True,
        "Register Execution Log",
        "Linhas inválidas",
        "Invalid rows",
        "50 linhas na Quarantine, 25 de 25 checagens",
        "50 rows in Quarantine, 25 of 25 checks",
        "A cópia dos dados recebeu 50 defeitos de propósito: 30 itens repetidos e 20 "
        "preços negativos. A Quarantine separou os 50, e a tabela ficou com as 112.630 "
        "linhas válidas. O risco foi 86 (alto), com recomendação de bloquear a publicação.",
        "The copy of the data received 50 defects on purpose: 30 repeated items and 20 "
        "negative prices. Quarantine set all 50 aside, and the table kept the 112,630 "
        "valid rows. The risk score was 86 (high), with a recommendation to block "
        "publication.",
        (
            StepRun("Schedule Trigger", 1),
            StepRun("Check Input Files", 11),
            StepRun("Build Analytical Table", 21_321),
            StepRun("Run Data Quality Checks", 511),
            StepRun("Quality Approved?", 20),
            StepRun("Run LGPD Classification", 1_911),
            StepRun("Run Privacy Risk Scoring", 1_896),
            StepRun("Generate Governance Docs", 2_341),
            StepRun("Register Execution Log", 55),
        ),
        quarantined_rows=50,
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
    # The limit keeps the drawing in proportion to the text on very wide screens.
    # Small screens get the vertical drawing, because the wide one would be unreadable.
    st.html(
        "<style>.st-key-n8n_section,.st-key-n8n_template{max-width:1280px}"
        ".st-key-n8n_narrow{display:none}"
        "@media(max-width:1200px){.st-key-n8n_wide{display:none}"
        ".st-key-n8n_narrow{display:flex;max-width:560px}}</style>"
    )
    with st.container(key="n8n_section"):
        st.header("Recorded executions" if is_en else "Execuções registradas")
        _render_execution(is_en, locale)
        _render_decisions(is_en)


def _render_execution(is_en: bool, locale: Locale) -> None:
    with st.container(
        horizontal=True, vertical_alignment="bottom", horizontal_alignment="distribute"
    ):
        # The index is stable when the language changes.
        selected = st.segmented_control(
            "Scenario" if is_en else "Cenário",
            range(len(RECORDED_EXECUTIONS)),
            format_func=lambda index: (
                RECORDED_EXECUTIONS[index].scenario_en
                if is_en
                else RECORDED_EXECUTIONS[index].scenario_pt
            ),
            default=0,
            required=True,
            wrap=True,
            key="n8n_execution",
        )
        animated = st.toggle(
            "Animate" if is_en else "Animar", value=True, key="n8n_animate"
        )
    execution = RECORDED_EXECUTIONS[selected or 0]
    outcome = execution.outcome_en if is_en else execution.outcome_pt
    badge = ":blue-badge[:material/check: " if execution.succeeded else ":red-badge[:material/block: "
    st.markdown(f"{badge}{outcome}] {execution_details(execution, locale)}")
    st.write(execution.reading_en if is_en else execution.reading_pt)
    scenario = execution.scenario_en if is_en else execution.scenario_pt
    description = (
        f"Local n8n workflow. {scenario}. {outcome}."
        if is_en
        else f"Fluxo local do n8n. {scenario}. {outcome}."
    )
    for key, narrow in (("n8n_wide", False), ("n8n_narrow", True)):
        with st.container(key=key):
            st.image(
                workflow_svg(
                    execution.steps,
                    locale,
                    animated=animated,
                    dark=st.context.theme.type == "dark",
                    narrow=narrow,
                    quarantined=execution.quarantined_rows,
                ),
                width="stretch",
                alt=description,
            )
    st.caption(
        "Recorded steps and times, not a live status. The animation shows the order, "
        "not the real speed."
        if is_en
        else "Etapas e tempos do registro, não um status ao vivo. A animação mostra a "
        "ordem, não a velocidade real."
    )
    st.subheader("What each step does" if is_en else "O que cada etapa faz")
    lanes = legend(locale)
    for column, (lane, steps) in zip(st.columns(len(lanes)), lanes, strict=True):
        with column:
            st.markdown(f"**{lane}**")
            st.markdown("\n".join(f"- **{name}:** {plain}" for name, plain in steps))
    st.caption(
        "Quarantine is part of the build, not a separate n8n step."
        if is_en
        else "A Quarantine faz parte do build da fato, não é uma etapa separada no n8n."
    )


def _render_decisions(is_en: bool) -> None:
    st.header("Design decisions" if is_en else "Decisões do fluxo")
    decisions = (
        (
            (
                "Invalid rows leave, valid rows go on",
                "Repeated rows, rows without a key or with negative values go to "
                "Quarantine. They do not return on their own: the source is corrected.",
            ),
            (
                "Quality comes first",
                "A failed check stops the workflow before the classification. No "
                "governance document is created from a table that failed.",
            ),
            (
                "Errors have their own workflow",
                "The main workflow stops, and a second one records the failure. The "
                "log does not depend on the step that failed.",
            ),
            (
                "Running is not publishing",
                "The workflow ends at the log. Publication has its own gate and "
                "depends on a person's approval.",
            ),
        )
        if is_en
        else (
            (
                "Linha inválida sai, válida segue",
                "Linhas repetidas, sem chave ou com valor negativo vão para a "
                "Quarantine. Elas não voltam sozinhas: a correção é feita na origem.",
            ),
            (
                "A qualidade vem antes",
                "Uma checagem reprovada interrompe o fluxo antes da classificação. Nenhum "
                "documento de governança sai de uma tabela reprovada.",
            ),
            (
                "O erro tem fluxo próprio",
                "O fluxo principal é interrompido, e um segundo registra a falha. O registro "
                "não depende da etapa que falhou.",
            ),
            (
                "Executar não é publicar",
                "O fluxo termina no registro. A publicação tem um gate próprio e "
                "depende da aprovação de uma pessoa.",
            ),
        )
    )
    for column, (title, text) in zip(st.columns(len(decisions)), decisions, strict=True):
        with column:
            st.markdown(f"**{title}**")
            st.write(text)
    st.markdown(
        "**Limits.** The demonstration runs on a personal computer, only while it is on. "
        "It has no automatic retry, and failures go to the log, without sending alerts."
        if is_en
        else "**Limites.** A demonstração roda em um computador pessoal, só enquanto ele "
        "está ligado. Não há nova tentativa automática, e as falhas vão para o log, sem "
        "envio de alertas."
    )
    st.link_button(
        "Run it on your computer" if is_en else "Rodar no seu computador",
        f"{PUBLIC_REPOSITORY}/tree/main/workflows/n8n/local",
        icon=":material/terminal:",
    )
