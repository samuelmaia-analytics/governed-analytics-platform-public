"""Offline demonstration of the checks applied to model answers."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.genai_feature_extraction import contract_violations, unsupported_values

SOURCE_TITLE = "Capa carteira para celular"
SOURCE_TEXT = (
    "Capa carteira em couro sintético, com alça de mão, três porta-cartões e espelho "
    "interno. Tem costura reforçada e apoio para assistir a vídeos. Compatível com "
    "Modelo X10."
)
_VALID: dict[str, Any] = {
    "category": "Acessórios para celular",
    "material": "couro sintético",
    "compatibility": ["Modelo X10"],
    "quality_signals": ["costura reforçada"],
    "functional_features": ["alça de mão", "três porta-cartões", "espelho interno"],
    "security_features": [],
    "aesthetic_signals": [],
    "target_use_cases": ["assistir a vídeos"],
    "summary": "Capa carteira com porta-cartões, espelho e apoio.",
}
# Portuguese label, English label, model answer.
SCENARIOS: tuple[tuple[str, str, dict[str, Any]], ...] = (
    ("Resposta correta", "Correct answer", _VALID),
    (
        "Atributo inventado",
        "Invented attribute",
        {**_VALID, "security_features": ["bloqueio RFID"]},
    ),
    (
        "Formato errado",
        "Wrong format",
        {
            **{key: value for key, value in _VALID.items() if key != "summary"},
            "compatibility": "Modelo X10",
        },
    ),
)
_FIELDS_PT = {
    "category": "Categoria",
    "material": "Material",
    "compatibility": "Compatibilidade",
    "quality_signals": "Qualidade",
    "functional_features": "Funções",
    "security_features": "Segurança",
    "aesthetic_signals": "Estética",
    "target_use_cases": "Usos",
    "summary": "Resumo",
}
_FIELDS_EN = {
    "category": "Category",
    "material": "Material",
    "compatibility": "Compatibility",
    "quality_signals": "Quality",
    "functional_features": "Functions",
    "security_features": "Security",
    "aesthetic_signals": "Aesthetics",
    "target_use_cases": "Uses",
    "summary": "Summary",
}


def _shown(value: Any) -> str:
    if isinstance(value, list):
        return ", ".join(str(item) for item in value) or "—"
    return "—" if value is None else str(value)


def render_genai_demo(is_en: bool) -> None:
    st.markdown(
        "A language model turns product text into columns. Before saving, the project "
        "checks the format of the answer and whether each attribute is in the text."
        if is_en
        else "Um modelo de linguagem transforma o texto de um produto em colunas. Antes de "
        "gravar, o projeto confere o formato da resposta e se cada atributo está no texto."
    )
    st.header("Can this answer be saved?" if is_en else "Esta resposta pode ser gravada?")
    selected = st.segmented_control(
        "Model answer" if is_en else "Resposta do modelo",
        range(len(SCENARIOS)),
        format_func=lambda index: SCENARIOS[index][1 if is_en else 0],
        default=0,
        required=True,
        wrap=True,
        key="genai_scenario",
    )
    features = SCENARIOS[selected or 0][2]
    labels = _FIELDS_EN if is_en else _FIELDS_PT
    violations = contract_violations(features)
    unsupported = (
        {} if violations else unsupported_values(features, f"{SOURCE_TITLE}. {SOURCE_TEXT}")
    )
    if violations:
        fields = ", ".join(labels.get(field, field) for field in violations)
        st.error(
            f"Rejected. Missing fields or wrong type: {fields}."
            if is_en
            else f"Recusada. Campos ausentes ou com tipo errado: {fields}.",
            icon=":material/block:",
        )
    elif unsupported:
        items = ", ".join(item for values in unsupported.values() for item in values)
        st.warning(
            f"Needs review. Not found in the text: {items}."
            if is_en
            else f"Precisa de revisão. Não está no texto: {items}.",
            icon=":material/rate_review:",
        )
    else:
        st.success(
            "Accepted. The format is right and the checked attributes are in the text."
            if is_en
            else "Aceita. O formato está certo e os atributos conferidos estão no texto.",
            icon=":material/check_circle:",
        )

    source, answer = st.columns([2, 3], gap="large")
    with source:
        st.subheader("Product text" if is_en else "Texto do produto")
        st.markdown(f"**{SOURCE_TITLE}**")
        st.write(SOURCE_TEXT)
        if is_en:
            st.caption("The example is in Portuguese.")
    with answer:
        st.subheader("Answer in columns" if is_en else "Resposta em colunas")
        status = (
            ("Format error", "Not in the text", "In the text", "Not checked against the text")
            if is_en
            else ("Erro de formato", "Não está no texto", "Está no texto", "Não comparado ao texto")
        )
        rows = []
        for field, label in labels.items():
            value = features.get(field)
            if field in violations:
                result = status[0]
            elif field in unsupported:
                result = status[1]
            elif violations or not value or field in {"category", "summary", "target_use_cases"}:
                result = status[3] if value else "—"
            else:
                result = status[2]
            rows.append((label, _shown(value), result))
        st.table(
            pd.DataFrame(
                rows,
                columns=["Field", "Value", "Check"] if is_en else ["Campo", "Valor", "Conferência"],
            ),
            hide_index=True,
        )
    st.caption(
        "The text and the answers were written for this demonstration. The checks run now; "
        "no model is called."
        if is_en
        else "O texto e as respostas foram escritos para esta demonstração. As conferências "
        "rodam agora; nenhum modelo é chamado."
    )

    st.header("Design decisions" if is_en else "Decisões do projeto")
    decisions = (
        (
            (
                "Wrong format is not saved",
                "The answer must have the nine fields with the right types. If one fails, "
                "the extraction stops.",
            ),
            (
                "Without support, a person decides",
                "An attribute outside the text may be an invention or a synonym. The check "
                "marks it for review and does not correct it.",
            ),
            (
                "Inference is not evidence",
                "Category, uses and summary are interpretations of the model. They are not "
                "compared word by word.",
            ),
        )
        if is_en
        else (
            (
                "Formato errado não é gravado",
                "A resposta precisa ter os nove campos com os tipos certos. Se um falhar, "
                "a extração para.",
            ),
            (
                "Sem apoio, uma pessoa decide",
                "Um atributo fora do texto pode ser invenção ou sinônimo. A conferência "
                "marca para revisão, mas não corrige.",
            ),
            (
                "Interpretação não é evidência",
                "Categoria, usos e resumo são interpretações do modelo. Eles não são "
                "comparados palavra por palavra.",
            ),
        )
    )
    for column, (title, text) in zip(st.columns(len(decisions)), decisions, strict=True):
        with column:
            st.markdown(f"**{title}**")
            st.write(text)
    st.markdown(
        "**Limits.** The recorded extraction with a real model (gpt-4.1-mini) covered one "
        "product, before these checks existed. There is no accuracy measurement, and cost "
        "and latency were not recorded."
        if is_en
        else "**Limites.** A extração registrada com um modelo real (gpt-4.1-mini) cobriu um "
        "produto, antes de essas conferências existirem. Não há medição de acerto, e custo e "
        "latência não foram registrados."
    )
