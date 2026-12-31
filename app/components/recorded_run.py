"""Shared pieces of the pages that show a recorded test with the real Olist data."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import streamlit as st

_BRASILIA = timezone(timedelta(hours=-3))
_DATASET = "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"
_LICENSE = "https://creativecommons.org/licenses/by-nc-sa/4.0/"


@dataclass(frozen=True)
class RecordedCheck:
    name: str
    duration_ms: int
    text_pt: str
    text_en: str


def format_number(value: float, is_en: bool, decimals: int = 0) -> str:
    text = f"{value:,.{decimals}f}"
    return text if is_en else text.translate(str.maketrans(",.", ".,"))


def format_day(recorded_at: datetime, is_en: bool) -> str:
    local = recorded_at.astimezone(_BRASILIA)
    return local.strftime("%b %d, %Y, %H:%M" if is_en else "%d/%m/%Y, %H:%M")


def render_metrics(metrics: Sequence[tuple[str, str]]) -> None:
    with st.container(horizontal=True):
        for label, value in metrics:
            st.metric(label, value, border=True)


def render_checks(checks: Sequence[RecordedCheck], is_en: bool) -> None:
    header = (
        "| Check | Result | Time |" if is_en else "| Verificação | Resultado | Tempo |"
    )
    result = "Passed" if is_en else "Aprovada"
    lines = [
        f"| {item.text_en if is_en else item.text_pt} | {result} "
        f"| {format_number(item.duration_ms / 1000, is_en, 1)}&nbsp;s |"
        for item in checks
    ]
    st.markdown("\n".join((header, "| --- | --- | ---: |", *lines)))


def render_source(is_en: bool) -> None:
    st.caption(
        f"Source: [Brazilian E-Commerce Public Dataset by Olist]({_DATASET}), "
        f"[CC BY-NC-SA 4.0]({_LICENSE}). Changes: cleaned, joined and summed."
        if is_en
        else f"Fonte: [Brazilian E-Commerce Public Dataset by Olist]({_DATASET}), "
        f"[CC BY-NC-SA 4.0]({_LICENSE}). Alterações: limpeza, junção e soma."
    )
