"""Governance pages of the public visitor profile.

They show results of the current session and let the visitor try the real rules.
The internal pages keep the full diagnostics.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.components.recorded_run import format_number as _format_number
from app.i18n import LOCALE_EN_US, Locale
from app.views.data_quality import _CHART_COLUMN_LABELS, _RECOMMENDATION_LABELS
from app.views.eda import _render_column_analysis, _render_overview
from app.views.governance_control_center import (
    _presentation_gate_action,
    _presentation_gate_reason,
)
from src.data_loader import DEFAULT_PUBLIC_DEMO_DATASET
from src.data_quality import run_data_quality_checks
from src.governance_types import DataQualityResult, PrivacyRiskResult
from src.olist_totals import TOTALS_PATH, load_totals
from src.public_distribution_authorization import public_demo_authorization_complete
from src.public_revocation import PROJECT_ROOT
from src.publication_gate import (
    MIN_DATA_QUALITY_SCORE_REVIEW,
    PRIVACY_RISK_SCORE_HIGH,
    PRIVACY_RISK_SCORE_REVIEW,
    OperationalPublicationGateDecision,
    evaluate_publication_readiness,
)

_DECISIONS = {
    "Approved": ("Aprovado", "Approved"),
    "Needs Review": ("Em revisão", "Needs review"),
    "Blocked": ("Bloqueado", "Blocked"),
}
_OPERATIONAL = {
    "APPROVED": ("Aprovado", "Approved"),
    "APPROVED_WITH_WARNINGS": ("Aprovado com alertas", "Approved with warnings"),
    "BLOCKED": ("Bloqueado", "Blocked"),
}
_DOCUMENTS = {
    "public_readme": ("Apresentação do projeto", "Project introduction"),
    "public_scope": ("Escopo público", "Public scope"),
    "local_data_lake": ("Data lake local", "Local data lake"),
    "semantic_layer": ("Camada semântica", "Semantic layer"),
    "data_contracts": ("Contratos de dados", "Data contracts"),
}
_LEVELS = {
    "low": ("Baixo", "Low"),
    "medium": ("Médio", "Medium"),
    "high": ("Alto", "High"),
    "critical": ("Crítico", "Critical"),
}
_SEVERITIES = {
    "low": ("Baixa", "Low"),
    "medium": ("Média", "Medium"),
    "high": ("Alta", "High"),
    "critical": ("Crítica", "Critical"),
}
_ACTIONS = {
    "keep": ("Manter", "Keep"),
    "review": ("Revisar", "Review"),
    "mask": ("Mascarar", "Mask"),
    "anonymize": ("Anonimizar", "Anonymize"),
    "remove": ("Remover", "Remove"),
}
_CLASSES = {
    "non_personal": ("Não pessoal", "Non-personal"),
    "indirect_identifier": ("Identificador indireto", "Indirect identifier"),
    "personal_data": ("Dado pessoal", "Personal data"),
    "sensitive_personal_data": ("Dado pessoal sensível", "Sensitive personal data"),
}
_CHECKS = {
    "high_null_columns_over_30pct": (
        "Colunas com até 30% de ausência",
        "Columns with up to 30% missing",
    ),
    "duplicate_rows": ("Linhas sem repetição", "No repeated rows"),
    "constant_columns": (
        "Colunas com mais de um valor",
        "Columns with more than one value",
    ),
    "published_primary_key_not_null": (
        "Chave do item preenchida",
        "Item key is filled in",
    ),
    "published_primary_key_unique": (
        "Chave do item sem repetição",
        "Item key is unique",
    ),
    "published_order_item_positive": (
        "Número do item a partir de 1",
        "Item number starts at 1",
    ),
    "published_status_not_null": ("Status preenchido", "Status is filled in"),
    "published_status_allowed_values": (
        "Status previsto no contrato",
        "Status is in the contract",
    ),
    "published_order_date_not_null": (
        "Data do pedido preenchida",
        "Order date is filled in",
    ),
    "published_order_date_no_future": (
        "Data do pedido não futura",
        "Order date is not in the future",
    ),
    "published_total_item_value_not_null": (
        "Valor do item preenchido",
        "Item value is filled in",
    ),
    "published_total_item_value_non_negative": (
        "Valor do item não negativo",
        "Item value is not negative",
    ),
    "published_customer_key_not_null": ("Cliente preenchido", "Customer is filled in"),
    "published_seller_key_not_null": ("Vendedor preenchido", "Seller is filled in"),
    "published_customer_state_not_null": (
        "Estado do cliente preenchido",
        "Customer state is filled in",
    ),
    "schema_contract__missing_columns": (
        "Nenhuma coluna faltando",
        "No missing column",
    ),
    "schema_contract__unexpected_columns": (
        "Nenhuma coluna fora do contrato",
        "No column outside the contract",
    ),
    "schema_contract__min_rows": (
        "Quantidade mínima de linhas",
        "Minimum number of rows",
    ),
    "schema_contract__primary_key_duplicates": (
        "Chave do contrato sem repetição",
        "Contract key is unique",
    ),
}
_CHECK_PREFIXES = {
    "schema_contract__type__": ("Tipo de dado: ", "Data type: "),
    "negative_values__": ("Sem valor negativo: ", "No negative value: "),
    "future_dates__": ("Sem data futura: ", "No future date: "),
}
_REASONS_PT = {
    "Column name matches the governed technical-identifier policy.": "O nome consta na política de identificadores técnicos.",
    "Column name indicates sensitive data.": "O nome indica dado sensível.",
    "Column name indicates personal data.": "O nome indica dado pessoal.",
    "Column name indicates indirect identification risk.": "O nome indica risco de identificação indireta.",
    "No personal-data indicators found in column name.": "O nome não indica dado pessoal.",
    "Column has no values to profile.": "A coluna não tem valores para avaliar.",
    "Column has only null values.": "A coluna só tem valores ausentes.",
    "Value regex profiling skipped for numeric or temporal column.": "Valores numéricos e datas não passam pela busca de padrões.",
    "Regex matched email pattern in sampled values.": "Há padrão de e-mail nos valores avaliados.",
    "Regex matched CPF pattern in sampled values.": "Há padrão de CPF nos valores avaliados.",
    "Regex matched CNPJ pattern in sampled values.": "Há padrão de CNPJ nos valores avaliados.",
    "Regex matched IP pattern in sampled values.": "Há padrão de IP nos valores avaliados.",
    "Regex matched phone pattern in sampled values.": "Há padrão de telefone nos valores avaliados.",
    "No personal-data regex pattern matched sampled values.": "Nenhum padrão de dado pessoal nos valores avaliados.",
}
_RISK_PARTS = {
    "personal_data_exposure": ("Dados pessoais", "Personal data"),
    "sensitive_data_exposure": ("Dados sensíveis", "Sensitive data"),
    "indirect_identifier_exposure": (
        "Identificadores indiretos",
        "Indirect identifiers",
    ),
    "critical_null_penalty": ("Ausências em dados pessoais", "Missing personal data"),
    "direct_identifier_bonus": ("Identificador direto", "Direct identifier"),
    "volume_penalty": ("Volume de linhas", "Number of rows"),
}
# Portuguese and English labels.
_DEFECTS: dict[str, tuple[str, str]] = {
    "none": ("Nenhum", "None"),
    "duplicate": ("Linhas repetidas", "Repeated rows"),
    "negative": ("Valor negativo", "Negative value"),
    "status": ("Status desconhecido", "Unknown status"),
    "customer": ("Cliente ausente", "Missing customer"),
}
_BROKEN_ROWS = 3


def _pick(labels: dict[str, tuple[str, str]], key: str, is_en: bool) -> str:
    return labels[key][int(is_en)] if key in labels else key


def format_number(value: float, locale: Locale, *, decimals: int = 0) -> str:
    return _format_number(value, locale == LOCALE_EN_US, decimals)


def _count(value: int, singular: str, plural: str, locale: Locale) -> str:
    return f"{format_number(value, locale)} {singular if value == 1 else plural}"


def _title(
    portuguese: str, english: str, locale: Locale, *, sample: bool = True
) -> None:
    is_en = locale == LOCALE_EN_US
    st.title(english if is_en else portuguese)
    if sample:
        st.caption(
            "Results of a synthetic sample, checked row by row. No real customer or order is shown."
            if is_en
            else "Resultados de uma amostra sintética, conferida linha a linha. "
            "Nenhum cliente ou pedido real aparece aqui."
        )


def _bars(labels: list[str], values: list[float], text: list[str]) -> None:
    figure = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            text=text,
            textposition="auto",
            marker_color="#467fb1",
            hovertemplate="%{y}: %{text}<extra></extra>",
        )
    )
    figure.update_xaxes(visible=False, fixedrange=True)
    figure.update_yaxes(autorange="reversed", automargin=True, fixedrange=True)
    figure.update_layout(
        margin=dict(l=12, r=12, t=8, b=8), height=40 + 34 * len(labels)
    )
    st.plotly_chart(figure, width="stretch", config={"displayModeBar": False})


def _check_name(name: str, is_en: bool) -> str:
    for prefix, labels in _CHECK_PREFIXES.items():
        if name.startswith(prefix):
            return labels[int(is_en)] + name.removeprefix(prefix)
    return _pick(_CHECKS, name, is_en)


def _reason(text: str, is_en: bool) -> str:
    if is_en:
        return text
    for english, portuguese in _REASONS_PT.items():
        text = text.replace(english, portuguese)
    return text


def _quality_score(results: DataQualityResult) -> int:
    return max(0, 100 - 10 * int(results["failed_checks_count"]))


def _critical_failures(results: DataQualityResult) -> int:
    return sum(
        check["status"] == "FAIL" and check["severity"] in {"high", "critical"}
        for check in results["checks"]
    )


def break_rows(sample: pd.DataFrame, defect: str) -> pd.DataFrame:
    """Return a copy with one known defect in three rows."""
    broken = sample.copy()
    rows = broken.index[:_BROKEN_ROWS]
    if defect == "duplicate":
        return pd.concat([broken, broken.loc[rows]], ignore_index=True)
    if defect == "negative":
        broken.loc[rows, "total_item_value"] = -50.0
    elif defect == "status":
        broken.loc[rows, "order_status"] = "unknown"
    elif defect == "customer":
        broken.loc[rows, "customer_unique_id"] = None
    return broken


def _failed_table(checks: list[Any], locale: Locale) -> pd.DataFrame:
    is_en = locale == LOCALE_EN_US
    return pd.DataFrame(
        [
            {
                ("Check" if is_en else "Validação"): _check_name(
                    check["check_name"], is_en
                ),
                ("Severity" if is_en else "Severidade"): _pick(
                    _SEVERITIES, check["severity"], is_en
                ),
                ("Rows" if is_en else "Linhas"): format_number(
                    check["affected_rows"], locale
                )
                if check["affected_rows"]
                else "—",
            }
            for check in checks
        ]
    )


def _render_quality_demo(df: pd.DataFrame, locale: Locale) -> None:
    is_en = locale == LOCALE_EN_US
    st.header("Break the data" if is_en else "Teste com um defeito")
    st.write(
        f"Choose a defect. It goes into {_BROKEN_ROWS} rows of a copy of the sample, "
        "and the same checks run again."
        if is_en
        else f"Escolha um defeito. Ele entra em {_BROKEN_ROWS} linhas de uma cópia da amostra, "
        "e as mesmas validações rodam de novo."
    )
    # The language is part of the key: otherwise the old label stays after a switch.
    defect = st.selectbox(
        "Defect" if is_en else "Defeito",
        list(_DEFECTS),
        index=1,
        format_func=lambda key: _pick(_DEFECTS, key, is_en),
        key=f"quality_defect_{locale}",
    )
    results = run_data_quality_checks(
        break_rows(df, defect), dataset_name="fact_orders_dashboard"
    )
    failed = [check for check in results["checks"] if check["status"] == "FAIL"]
    if not failed:
        st.success(
            f"All {len(results['checks'])} checks passed. The data can move on."
            if is_en
            else f"As {len(results['checks'])} validações passaram. Os dados podem seguir."
        )
        return
    st.error(
        f"Publication blocked: {_count(len(failed), 'check', 'checks', locale)} failed."
        if is_en
        else f"Publicação bloqueada: {_count(len(failed), 'validação falhou', 'validações falharam', locale)}."
    )
    st.table(_failed_table(failed, locale), hide_index=True)


def render_public_quality(
    df: pd.DataFrame, results: DataQualityResult, locale: Locale
) -> None:
    is_en = locale == LOCALE_EN_US
    _title("Qualidade dos dados", "Data quality", locale)
    checks = results["checks"]
    failed = [check for check in checks if check["status"] == "FAIL"]
    columns = st.columns(3)
    columns[0].metric(
        "Quality score" if is_en else "Nota de qualidade",
        f"{_quality_score(results)} / 100",
    )
    columns[1].metric(
        "Checks passed" if is_en else "Validações aprovadas",
        f"{len(checks) - len(failed)} {'of' if is_en else 'de'} {len(checks)}",
    )
    columns[2].metric(
        "Rows checked" if is_en else "Linhas conferidas",
        format_number(results["total_rows"], locale),
    )
    st.caption(
        "Each failed check takes 10 points from the score."
        if is_en
        else "Cada validação reprovada tira 10 pontos da nota."
    )
    if failed:
        st.table(_failed_table(failed, locale), hide_index=True)

    st.header("What is checked" if is_en else "O que é validado")
    families = [
        (
            (
                "Schema contract",
                "Expected columns, data types, key and minimum number of rows",
            )
            if is_en
            else (
                "Contrato de esquema",
                "Colunas previstas, tipos de dado, chave e mínimo de linhas",
            ),
            lambda name: name.startswith("schema_contract__"),
        ),
        (
            ("Business rules", "Filled-in keys, valid status, dates and values")
            if is_en
            else (
                "Regras de negócio",
                "Chaves preenchidas, status válido, datas e valores",
            ),
            lambda name: name.startswith("published_"),
        ),
    ]
    rows: list[tuple[str, str, list[Any]]] = []
    seen: set[str] = set()
    for (label, description), belongs in families:
        group = [check for check in checks if belongs(check["check_name"])]
        seen.update(check["check_name"] for check in group)
        rows.append((label, description, group))
    rows.append(
        (
            "General profile" if is_en else "Perfil geral",
            "Repeated rows, missing values, negative values and future dates"
            if is_en
            else "Linhas repetidas, ausências, valores negativos e datas futuras",
            [check for check in checks if check["check_name"] not in seen],
        )
    )
    st.table(
        pd.DataFrame(
            [
                {
                    ("Group" if is_en else "Grupo"): label,
                    ("What it checks" if is_en else "O que confere"): description,
                    (
                        "Passed" if is_en else "Aprovadas"
                    ): f"{sum(check['status'] == 'PASS' for check in group)} {'of' if is_en else 'de'} {len(group)}",
                }
                for label, description, group in rows
                if group
            ]
        ),
        hide_index=True,
    )

    _render_quality_demo(df, locale)

    missing = sorted(
        (
            (name, value)
            for name, value in results["null_pct_by_column"].items()
            if value > 0
        ),
        key=lambda item: -item[1],
    )[:10]
    if missing:
        st.header("Missing values" if is_en else "Valores ausentes")
        st.write(
            "The contract allows them in these fields: an order that was not delivered has no "
            "delivery date, and not every customer leaves a rating."
            if is_en
            else "O contrato permite ausência nestes campos: um pedido não entregue não tem data de "
            "entrega, e nem todo cliente avalia a compra."
        )
        _bars(
            [
                name if is_en else _CHART_COLUMN_LABELS.get(name, name)
                for name, _ in missing
            ],
            [value for _, value in missing],
            [f"{format_number(value, locale, decimals=1)}%" for _, value in missing],
        )
    with st.expander("All checks" if is_en else "Todas as validações"):
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        ("Check" if is_en else "Validação"): _check_name(
                            check["check_name"], is_en
                        ),
                        ("Result" if is_en else "Resultado"): (
                            ("Passed" if is_en else "Aprovada")
                            if check["status"] == "PASS"
                            else ("Failed" if is_en else "Reprovada")
                        ),
                        ("What to do" if is_en else "O que fazer"): (
                            "—"
                            if check["status"] == "PASS"
                            else check["recommendation"]
                            if is_en
                            else _RECOMMENDATION_LABELS.get(
                                check["recommendation"], check["recommendation"]
                            )
                        ),
                    }
                    for check in checks
                ]
            ),
            width="stretch",
            hide_index=True,
        )


def render_public_catalog(
    df: pd.DataFrame, classification: pd.DataFrame, locale: Locale
) -> None:
    is_en = locale == LOCALE_EN_US
    _title("Contratos e catálogo", "Contracts and catalog", locale)
    care = classification[classification["recommended_action"] != "keep"]
    columns = st.columns(3)
    columns[0].metric(
        "Columns" if is_en else "Colunas", format_number(len(df.columns), locale)
    )
    columns[1].metric(
        "Need care" if is_en else "Pedem cuidado", format_number(len(care), locale)
    )
    columns[2].metric("Rows" if is_en else "Linhas", format_number(len(df), locale))

    left, right = st.columns([3, 2])
    search = left.text_input(
        "Search column" if is_en else "Buscar coluna",
        placeholder="E.g. order" if is_en else "Ex.: order",
        key="public_catalog_search",
    )
    options = sorted(classification["lgpd_classification"].dropna().unique())
    selected = right.multiselect(
        "Classification" if is_en else "Classificação",
        options,
        format_func=lambda value: _pick(_CLASSES, value, is_en),
        placeholder="Choose options" if is_en else "Selecione as opções",
        key=f"public_catalog_class_{locale}",
    )
    catalog = pd.DataFrame(
        {
            "column_name": df.columns,
            "dtype": [str(dtype) for dtype in df.dtypes],
            "missing": (df.isna().mean() * 100).to_numpy(),
            "distinct": [df[column].nunique() for column in df.columns],
        }
    ).merge(
        classification[["column_name", "lgpd_classification", "recommended_action"]],
        on="column_name",
        how="left",
    )
    shown = catalog[
        catalog["column_name"].str.contains(search.strip(), case=False, regex=False)
    ]
    if selected:
        shown = shown[shown["lgpd_classification"].isin(selected)]
    if shown.empty:
        st.info(
            "No column matches the filters."
            if is_en
            else "Nenhuma coluna atende aos filtros."
        )
        return
    types = {
        "object": ("Texto", "Text"),
        "string": ("Texto", "Text"),
        "str": ("Texto", "Text"),
        "float64": ("Decimal", "Decimal"),
        "int64": ("Inteiro", "Integer"),
        "int32": ("Inteiro", "Integer"),
        "bool": ("Sim ou não", "Yes or no"),
    }
    st.caption(
        f"{format_number(len(shown), locale)} of {_count(len(catalog), 'column', 'columns', locale)}"
        if is_en
        else f"{format_number(len(shown), locale)} de {_count(len(catalog), 'coluna', 'colunas', locale)}"
    )
    st.dataframe(
        pd.DataFrame(
            {
                ("Column" if is_en else "Coluna"): shown["column_name"],
                ("Type" if is_en else "Tipo"): shown["dtype"].map(
                    lambda value: (
                        ("Date" if is_en else "Data")
                        if value.startswith("datetime")
                        else _pick(types, value, is_en)
                    )
                ),
                ("Missing" if is_en else "Ausentes"): shown["missing"].map(
                    lambda value: f"{format_number(value, locale, decimals=1)}%"
                ),
                ("Distinct values" if is_en else "Valores distintos"): shown[
                    "distinct"
                ].map(lambda value: format_number(value, locale)),
                ("Classification" if is_en else "Classificação"): shown[
                    "lgpd_classification"
                ].map(lambda value: _pick(_CLASSES, value, is_en)),
                ("Treatment" if is_en else "Tratamento"): shown[
                    "recommended_action"
                ].map(lambda value: _pick(_ACTIONS, value, is_en)),
            }
        ),
        width="stretch",
        hide_index=True,
        height=min(620, 38 + 35 * len(shown)),
    )
    st.caption(
        "The classification comes from the column name and from patterns in the values, such as "
        "e-mail and CPF."
        if is_en
        else "A classificação vem do nome da coluna e de padrões nos valores, como e-mail e CPF."
    )


def _care_columns(classification: pd.DataFrame) -> pd.DataFrame:
    order = {"sensitive_personal_data": 0, "personal_data": 1, "indirect_identifier": 2}
    care = classification[classification["lgpd_classification"].isin(order)]
    return care.sort_values(
        ["lgpd_classification", "column_name"],
        key=lambda column: (
            column.map(order) if column.name == "lgpd_classification" else column
        ),
    )


def _care_table(care: pd.DataFrame, locale: Locale) -> pd.DataFrame:
    is_en = locale == LOCALE_EN_US
    return pd.DataFrame(
        {
            ("Column" if is_en else "Coluna"): care["column_name"],
            ("Classification" if is_en else "Classificação"): care[
                "lgpd_classification"
            ].map(lambda value: _pick(_CLASSES, value, is_en)),
            ("Treatment" if is_en else "Tratamento"): care["recommended_action"].map(
                lambda value: _pick(_ACTIONS, value, is_en)
            ),
        }
    )


def render_public_privacy(
    classification: pd.DataFrame, risk: PrivacyRiskResult, locale: Locale
) -> None:
    is_en = locale == LOCALE_EN_US
    _title("LGPD e privacidade", "Privacy and LGPD", locale)
    counts = classification["lgpd_classification"].value_counts()
    columns = st.columns(3)
    columns[0].metric(
        "Privacy risk" if is_en else "Risco de privacidade", f"{risk['score']} / 100"
    )
    columns[1].metric(
        "Level" if is_en else "Nível", _pick(_LEVELS, risk["risk_level"], is_en)
    )
    columns[2].metric(
        "Sensitive columns" if is_en else "Colunas sensíveis",
        format_number(int(counts.get("sensitive_personal_data", 0)), locale),
    )
    st.caption(
        "The score measures exposure before the treatment. It does not replace a legal review or "
        "a data protection impact assessment."
        if is_en
        else "A nota mede a exposição antes do tratamento. Ela não substitui análise jurídica nem RIPD."
    )

    st.header("Where the score comes from" if is_en else "De onde vem a nota")
    parts = sorted(
        (
            (name, points)
            for name, points in risk["score_components"].items()
            if points > 0
        ),
        key=lambda item: -item[1],
    )
    if parts:
        _bars(
            [_pick(_RISK_PARTS, name, is_en) for name, _ in parts],
            [points for _, points in parts],
            [
                _count(
                    int(points),
                    "point" if is_en else "ponto",
                    "points" if is_en else "pontos",
                    locale,
                )
                for _, points in parts
            ],
        )
    else:
        st.info(
            "No exposure was found." if is_en else "Nenhuma exposição foi encontrada."
        )

    st.header("Columns that need care" if is_en else "Colunas que pedem cuidado")
    care = _care_columns(classification)
    if care.empty:
        st.info(
            "No column needs treatment."
            if is_en
            else "Nenhuma coluna precisa de tratamento."
        )
    else:
        others = len(classification) - len(care)
        st.write(
            f"The other {_count(others, 'column was', 'columns were', locale)} classified as non-personal."
            if is_en
            else f"As outras {_count(others, 'coluna foi', 'colunas foram', locale)} classificadas como não pessoais."
        )
        st.table(_care_table(care, locale), hide_index=True)
        st.markdown("**Why**" if is_en else "**Motivos**")
        st.markdown(
            "\n".join(
                f"- `{'`, `'.join(group['column_name'])}`: {_reason(str(reason), is_en)}"
                for reason, group in care.groupby("reason", sort=False)
            )
        )
    st.caption(
        "Mask: the value is hidden before sharing. Review: a person decides if the column can go out. "
        "Alone, an indirect identifier does not identify anyone, but combined with others it may."
        if is_en
        else "Mascarar: o valor é ocultado antes de compartilhar. Revisar: uma pessoa decide se a coluna "
        "pode sair. Sozinho, um identificador indireto não aponta ninguém, mas combinado com outros pode."
    )


def render_public_gate(
    gate: OperationalPublicationGateDecision | None, locale: Locale
) -> None:
    is_en = locale == LOCALE_EN_US
    _title("Publication Gate", "Publication Gate", locale, sample=False)
    st.write(
        "Before any data goes out, the gate decides: approve, send to review or block. "
        "Change the values and see the decision of the project's rule."
        if is_en
        else "Antes de qualquer dado sair, o gate decide: aprovar, mandar para revisão ou bloquear. "
        "Mude os valores e veja a decisão da regra do projeto."
    )
    st.header("Try the rule" if is_en else "Teste a regra")
    left, right = st.columns(2, gap="large")
    with left:
        quality = st.slider(
            "Quality score" if is_en else "Nota de qualidade",
            0,
            100,
            90,
            key="gate_quality",
        )
        risk = st.slider(
            "Privacy risk" if is_en else "Risco de privacidade",
            0,
            100,
            65,
            key="gate_risk",
        )
        critical = st.toggle(
            "A critical check failed" if is_en else "Uma validação crítica falhou",
            key="gate_critical",
        )
        sensitive = st.toggle(
            "There is sensitive data without protection"
            if is_en
            else "Há dado sensível sem proteção",
            key="gate_sensitive",
        )
        schema = st.toggle(
            "The schema contract failed" if is_en else "O contrato de esquema falhou",
            key="gate_schema",
        )
        stale = st.toggle(
            "The data is out of date" if is_en else "Os dados estão desatualizados",
            key="gate_stale",
        )
    result = evaluate_publication_readiness(
        data_quality_score=quality,
        privacy_risk_score=risk,
        critical_rule_failures=int(critical),
        freshness_status="stale" if stale else "fresh",
        schema_contract_status="failed" if schema else "passed",
        has_sensitive_data_without_protection=sensitive,
    )
    with right:
        show = {
            "Approved": st.success,
            "Needs Review": st.warning,
            "Blocked": st.error,
        }[result.decision]
        show(
            f"**{_pick(_DECISIONS, result.decision, is_en)}** · "
            + (
                f"severity: {_pick(_SEVERITIES, result.severity.lower(), is_en).lower()}"
                if is_en
                else f"severidade: {_pick(_SEVERITIES, result.severity.lower(), is_en).lower()}"
            )
        )
        st.markdown("**Why**" if is_en else "**Motivos**")
        st.markdown(
            "\n".join(
                f"- {_presentation_gate_reason(item, is_en=is_en)}"
                for item in result.reasons
            )
        )
        st.markdown("**What to do**" if is_en else "**O que fazer**")
        st.markdown(
            "\n".join(
                f"- {_presentation_gate_action(item, is_en=is_en)}"
                for item in result.required_actions
            )
        )

    st.header("The rule" if is_en else "A regra")
    st.table(
        pd.DataFrame(
            [
                (
                    "Blocks" if is_en else "Bloqueia",
                    "Critical check failed, sensitive data without protection or schema contract failed"
                    if is_en
                    else "Validação crítica reprovada, dado sensível sem proteção ou contrato de esquema reprovado",
                ),
                (
                    "Sends to review" if is_en else "Manda para revisão",
                    f"Quality below {MIN_DATA_QUALITY_SCORE_REVIEW}, privacy risk from {PRIVACY_RISK_SCORE_REVIEW} "
                    f"(high severity from {PRIVACY_RISK_SCORE_HIGH}) or data out of date"
                    if is_en
                    else f"Qualidade abaixo de {MIN_DATA_QUALITY_SCORE_REVIEW}, risco de privacidade a partir de "
                    f"{PRIVACY_RISK_SCORE_REVIEW} (severidade alta a partir de {PRIVACY_RISK_SCORE_HIGH}) ou dados desatualizados",
                ),
                (
                    "Approves" if is_en else "Aprova",
                    "None of the cases above" if is_en else "Nenhum dos casos acima",
                ),
            ],
            columns=["Decision", "When"] if is_en else ["Decisão", "Quando"],
        ),
        hide_index=True,
    )
    st.header("Decision for this sample" if is_en else "Decisão desta amostra")
    if gate is None:
        st.info(
            "No sample is available, so there is no decision."
            if is_en
            else "Sem amostra disponível, não há decisão."
        )
        return
    columns = st.columns(3)
    columns[0].metric(
        "Operational decision" if is_en else "Decisão operacional",
        _pick(_OPERATIONAL, gate.decision, is_en),
    )
    columns[1].metric(
        "Checks passed" if is_en else "Validações aprovadas",
        f"{gate.pass_checks}/{gate.total_checks}",
    )
    columns[2].metric(
        "Failed checks" if is_en else "Validações reprovadas", str(gate.fail_checks)
    )
    st.write(
        "This lock is stricter than the rule above: one failed check, or a file without approval "
        "for its exact content, blocks the sample."
        if is_en
        else "Esta trava é mais rígida que a regra acima: uma validação reprovada, ou um arquivo sem "
        "aprovação para o conteúdo exato, bloqueia a amostra."
    )


def render_public_controls(
    classification: pd.DataFrame,
    risk: PrivacyRiskResult,
    results: DataQualityResult,
    gate: OperationalPublicationGateDecision | None,
    locale: Locale,
) -> None:
    is_en = locale == LOCALE_EN_US
    _title("Central de controles", "Control center", locale)
    schema = [
        check
        for check in results["checks"]
        if check["check_name"].startswith("schema_contract__")
    ]
    passed = sum(check["status"] == "PASS" for check in schema)
    sensitive = classification[
        classification["lgpd_classification"] == "sensitive_personal_data"
    ]
    exposed = int(
        (~sensitive["recommended_action"].isin(["anonymize", "remove"])).sum()
    )
    critical = _critical_failures(results)
    score = _quality_score(results)
    word = "of" if is_en else "de"
    rows = [
        (
            "Quality" if is_en else "Qualidade",
            f"Score from {MIN_DATA_QUALITY_SCORE_REVIEW}"
            if is_en
            else f"Nota a partir de {MIN_DATA_QUALITY_SCORE_REVIEW}",
            f"{score} / 100",
            score >= MIN_DATA_QUALITY_SCORE_REVIEW,
        ),
        (
            "Critical checks" if is_en else "Validações críticas",
            "No failure" if is_en else "Nenhuma falha",
            _count(
                critical,
                "failure" if is_en else "falha",
                "failures" if is_en else "falhas",
                locale,
            ),
            critical == 0,
        ),
        (
            "Schema contract" if is_en else "Contrato de esquema",
            "All checks pass" if is_en else "Todas as validações aprovadas",
            f"{passed} {word} {len(schema)}",
            bool(schema) and passed == len(schema),
        ),
        (
            "Privacy risk" if is_en else "Risco de privacidade",
            f"Below {PRIVACY_RISK_SCORE_REVIEW}"
            if is_en
            else f"Abaixo de {PRIVACY_RISK_SCORE_REVIEW}",
            f"{risk['score']} / 100",
            risk["score"] < PRIVACY_RISK_SCORE_REVIEW,
        ),
        (
            "Sensitive data" if is_en else "Dados sensíveis",
            "Anonymized or removed" if is_en else "Anonimizados ou removidos",
            _count(
                exposed,
                "column exposed" if is_en else "coluna exposta",
                "columns exposed" if is_en else "colunas expostas",
                locale,
            ),
            exposed == 0,
        ),
        (
            "Publication of the sample" if is_en else "Publicação da amostra",
            "Approval for the exact content"
            if is_en
            else "Aprovação para o conteúdo exato",
            ("Approved" if is_en else "Aprovada")
            if gate and gate.decision == "APPROVED"
            else ("Not approved" if is_en else "Não aprovada"),
            bool(gate and gate.decision == "APPROVED"),
        ),
    ]
    met = sum(ok for *_, ok in rows)
    columns = st.columns(3)
    columns[0].metric(
        "Controls met" if is_en else "Controles atendidos", f"{met} {word} {len(rows)}"
    )
    columns[1].metric("Quality" if is_en else "Qualidade", f"{score} / 100")
    columns[2].metric(
        "Privacy risk" if is_en else "Risco de privacidade", f"{risk['score']} / 100"
    )

    st.header("Controls" if is_en else "Controles")
    st.table(
        pd.DataFrame(
            [
                (
                    name,
                    rule,
                    value,
                    ("Met" if is_en else "Atendido")
                    if ok
                    else ("Not met" if is_en else "Não atendido"),
                )
                for name, rule, value, ok in rows
            ],
            columns=["Control", "Rule", "Result", "Status"]
            if is_en
            else ["Controle", "Regra", "Resultado", "Situação"],
        ),
        hide_index=True,
    )

    st.header("Before sharing" if is_en else "Antes de compartilhar")
    actions = classification["recommended_action"].value_counts()
    pending = [
        (int(actions.get(key, 0)), singular, plural)
        for key, singular, plural in (
            (
                ("remove", "column to remove", "columns to remove"),
                ("anonymize", "column to anonymize", "columns to anonymize"),
                ("mask", "column to mask", "columns to mask"),
                (
                    "review",
                    "column for a person to review",
                    "columns for a person to review",
                ),
            )
            if is_en
            else (
                ("remove", "coluna para remover", "colunas para remover"),
                ("anonymize", "coluna para anonimizar", "colunas para anonimizar"),
                ("mask", "coluna para mascarar", "colunas para mascarar"),
                (
                    "review",
                    "coluna para uma pessoa revisar",
                    "colunas para uma pessoa revisar",
                ),
            )
        )
    ]
    items = [
        f"- {_count(number, one, many, locale)}"
        for number, one, many in pending
        if number
    ]
    st.markdown(
        "\n".join(items) or ("- Nothing pending" if is_en else "- Nada pendente")
    )
    st.caption(
        "The columns and the reasons are in Privacy and LGPD. To see how each value changes the "
        "decision, open Publication Gate."
        if is_en
        else "As colunas e os motivos estão em LGPD e privacidade. Para ver como cada valor muda a "
        "decisão, abra Publication Gate."
    )


def _data_hash(name: str, confirmed: bool) -> str | None:
    """Return the SHA-256 of a file only when its approval was confirmed."""
    if not confirmed:
        return None
    return hashlib.sha256((PROJECT_ROOT / name).read_bytes()).hexdigest()


def render_public_evidence(
    documents: Sequence[tuple[str, str]], locale: Locale
) -> None:
    """Show the approved data and the documents, already checked by the caller."""
    is_en = locale == LOCALE_EN_US
    _title(
        "Evidências e rastreabilidade",
        "Evidence and traceability",
        locale,
        sample=False,
    )
    st.write(
        "Each public file has an approval for its exact content, identified by a SHA-256. "
        "If one byte changes, or if the approval is revoked, the dashboard stops using the file."
        if is_en
        else "Cada arquivo público tem uma aprovação para o conteúdo exato, identificado por um SHA-256. "
        "Se um byte mudar, ou se a aprovação for revogada, o painel deixa de usar o arquivo."
    )
    st.header("Approved data" if is_en else "Dados aprovados")
    files = (
        (
            "Real Olist totals" if is_en else "Totais reais do Olist",
            "Revenue, sellers and retention. No individual rows."
            if is_en
            else "Receita, vendedores e retenção. Sem linhas individuais.",
            _data_hash(TOTALS_PATH, load_totals(PROJECT_ROOT) is not None),
        ),
        (
            "Synthetic sample" if is_en else "Amostra sintética",
            "Quality, catalog, privacy and controls. No real customer or order."
            if is_en
            else "Qualidade, catálogo, privacidade e controles. Sem cliente ou pedido real.",
            _data_hash(
                DEFAULT_PUBLIC_DEMO_DATASET.relative_to(PROJECT_ROOT).as_posix(),
                public_demo_authorization_complete(PROJECT_ROOT),
            ),
        ),
    )
    for name, description, digest in files:
        with st.container(border=True):
            st.subheader(name)
            st.write(description)
            if digest is None:
                st.warning(
                    "Not in use: the content was not confirmed."
                    if is_en
                    else "Fora de uso: o conteúdo não foi confirmado."
                )
                continue
            st.code(digest, language=None, wrap_lines=True)
            st.caption("Checked in this session" if is_en else "Conferido nesta sessão")

    st.header("Approved documents" if is_en else "Documentos aprovados")
    for name, content in documents:
        with st.expander(_pick(_DOCUMENTS, name, is_en)):
            st.markdown(content)
    if not documents:
        st.info(
            "No document had its content confirmed in this environment."
            if is_en
            else "Nenhum documento teve o conteúdo confirmado neste ambiente."
        )

    st.header("Where to check each control" if is_en else "Onde conferir cada controle")
    rows = (
        [
            (
                "Quality checks",
                "Add a defect and see which check catches it",
                "Data Quality",
            ),
            (
                "Publication decision",
                "Change the values and see the decision",
                "Publication Gate",
            ),
            (
                "Isolation of invalid rows",
                "Recorded run with 50 rows sent to Quarantine",
                "n8n Automation",
            ),
            (
                "Read-only access",
                "Try write commands against the guard",
                "Snowflake Explorer",
            ),
            (
                "GenAI output contract",
                "See which fields go to review",
                "GenAI Insights",
            ),
        ]
        if is_en
        else [
            (
                "Validações de qualidade",
                "Coloque um defeito e veja qual validação o encontra",
                "Qualidade de Dados",
            ),
            (
                "Decisão de publicação",
                "Mude os valores e veja a decisão",
                "Publication Gate",
            ),
            (
                "Isolamento de linhas inválidas",
                "Execução registrada com 50 linhas na Quarantine",
                "Automação com n8n",
            ),
            (
                "Acesso só de leitura",
                "Teste comandos de escrita contra a proteção",
                "Explorador Snowflake",
            ),
            (
                "Contrato da saída de GenAI",
                "Veja quais campos vão para revisão",
                "Insights GenAI",
            ),
        ]
    )
    st.table(
        pd.DataFrame(
            rows,
            columns=["Control", "What to do", "Page"]
            if is_en
            else ["Controle", "O que fazer", "Página"],
        ),
        hide_index=True,
    )
    st.caption(
        "The data dictionary, the LGPD controls, the quality report and the sample impact assessment "
        "have not been approved for publication, so they are not shown."
        if is_en
        else "O dicionário de dados, os controles LGPD, o relatório de qualidade e o RIPD demonstrativo "
        "ainda não têm aprovação de publicação, por isso não aparecem."
    )


def render_public_eda(df: pd.DataFrame, locale: Locale) -> None:
    is_en = locale == LOCALE_EN_US
    _title("Análise exploratória", "Exploratory analysis", locale)
    overview, column = st.tabs(
        ["Overview", "Column analysis"]
        if is_en
        else ["Visão geral", "Análise por coluna"]
    )
    with overview:
        _render_overview(df, locale)
    with column:
        _render_column_analysis(df, locale)
