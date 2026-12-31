from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from app.components.genai_demo import SCENARIOS


def _page(locale: str, monkeypatch: pytest.MonkeyPatch) -> AppTest:
    monkeypatch.setenv("GAP_PUBLIC_VISITOR_MODE", "true")

    def page(locale: str) -> None:
        from app.views.genai_insights import render_genai_insights

        render_genai_insights(locale)  # type: ignore[arg-type]

    return AppTest.from_function(page, args=(locale,)).run()


@pytest.mark.parametrize(
    ("locale", "accepted", "review", "rejected"),
    [
        ("pt-BR", "Aceita.", "bloqueio RFID", "Compatibilidade, Resumo"),
        ("en-US", "Accepted.", "bloqueio RFID", "Compatibility, Summary"),
    ],
)
def test_visitor_sees_the_real_check_for_each_answer(
    monkeypatch: pytest.MonkeyPatch, locale: str, accepted: str, review: str, rejected: str
) -> None:
    from src import genai_feature_extraction

    monkeypatch.setattr(genai_feature_extraction, "call_openai", pytest.fail)
    app = _page(locale, monkeypatch)
    assert not app.exception
    assert app.success[0].value.startswith(accepted)

    app.session_state["genai_scenario"] = 1
    app.run()
    assert not app.success and review in app.warning[0].value

    app.session_state["genai_scenario"] = 2
    app.run()
    assert not app.warning and rejected in app.error[0].value


def test_the_scenarios_cover_one_case_of_each_result() -> None:
    from src.genai_feature_extraction import contract_violations

    assert [bool(contract_violations(answer)) for _, _, answer in SCENARIOS] == [False, False, True]
