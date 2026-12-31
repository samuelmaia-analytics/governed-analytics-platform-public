from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

import src.genai_feature_extraction as genai


def test_build_prompt_and_reference_extraction() -> None:
    prompt = genai.build_prompt("Phone Case", "Leather wallet case")
    df = pd.DataFrame(
        {
            "source_id": ["phone_case_001"],
            "title": ["Phone Case"],
            "product_description": ["Leather wallet case"],
        }
    )

    results = genai.extract_features(df, mode="reference", model="demo-model")

    assert "Return only valid JSON" in prompt
    assert results[0].extraction_mode == "reference"
    assert results[0].features["category"] == "Phone Accessories"


def test_extract_features_raises_for_missing_reference() -> None:
    df = pd.DataFrame(
        {
            "source_id": ["missing"],
            "title": ["Item"],
            "product_description": ["Desc"],
        }
    )

    with pytest.raises(KeyError):
        genai.extract_features(df, mode="reference", model="demo-model")


def test_flatten_results_write_jsonl_and_main(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    input_path = tmp_path / "input.csv"
    output_csv = tmp_path / "output" / "features.csv"
    output_jsonl = tmp_path / "output" / "features.jsonl"
    df = pd.DataFrame(
        {
            "source_id": ["phone_case_001"],
            "title": ["Phone Case"],
            "product_description": ["Leather wallet case"],
        }
    )
    df.to_csv(input_path, index=False)

    results = genai.extract_features(df, mode="reference", model="demo-model")
    flat_df = genai.flatten_results(results)
    genai.write_jsonl(results, output_jsonl)

    assert "category" in flat_df.columns
    assert output_jsonl.exists()
    first_line = output_jsonl.read_text(encoding="utf-8").splitlines()[0]
    assert json.loads(first_line)["source_id"] == "phone_case_001"

    class Args:
        pass

    Args.input = input_path
    Args.output_csv = output_csv
    Args.output_jsonl = output_jsonl
    Args.mode = "reference"
    Args.model = "demo-model"

    monkeypatch.setattr(genai, "parse_args", lambda: Args())
    genai.main()

    stdout = capsys.readouterr().out
    assert "Features geradas com sucesso" in stdout
    assert output_csv.exists()


def test_main_rejects_missing_required_columns(tmp_path: Path, monkeypatch) -> None:
    input_path = tmp_path / "bad.csv"
    pd.DataFrame({"source_id": ["x"], "title": ["y"]}).to_csv(input_path, index=False)

    class Args:
        pass

    Args.input = input_path
    Args.output_csv = tmp_path / "o.csv"
    Args.output_jsonl = tmp_path / "o.jsonl"
    Args.mode = "reference"
    Args.model = "demo-model"

    monkeypatch.setattr(genai, "parse_args", lambda: Args())

    with pytest.raises(ValueError):
        genai.main()


def test_call_openai_handles_http_error(monkeypatch) -> None:
    class DummySettings:
        class OpenAISettings:
            api_key = "token"

            @staticmethod
            def validate_credentials() -> None:
                return None

        openai = OpenAISettings()

    class DummyHttpError(genai.error.HTTPError):
        def __init__(self) -> None:
            super().__init__(
                url=genai.OPENAI_API_URL,
                code=401,
                msg="Unauthorized",
                hdrs=None,
                fp=None,
            )

        @staticmethod
        def read() -> bytes:
            return b'{"error":"unauthorized"}'

    def fake_urlopen(req, timeout: int = 60):  # type: ignore[override]
        raise DummyHttpError()

    monkeypatch.setattr(genai, "load_app_settings", lambda: DummySettings())
    monkeypatch.setattr(genai.request, "urlopen", fake_urlopen)

    with pytest.raises(RuntimeError, match="Erro ao chamar OpenAI API: 401"):
        genai.call_openai("prompt", model="gpt-4.1-mini")


def test_call_openai_handles_network_error(monkeypatch) -> None:
    class DummySettings:
        class OpenAISettings:
            api_key = "token"

            @staticmethod
            def validate_credentials() -> None:
                return None

        openai = OpenAISettings()

    def fake_urlopen(req, timeout: int = 60):  # type: ignore[override]
        raise genai.error.URLError("network down")

    monkeypatch.setattr(genai, "load_app_settings", lambda: DummySettings())
    monkeypatch.setattr(genai.request, "urlopen", fake_urlopen)

    with pytest.raises(RuntimeError, match="Falha de rede ao chamar OpenAI API"):
        genai.call_openai("prompt", model="gpt-4.1-mini")


def _valid_features() -> dict:
    return dict(genai.REFERENCE_OUTPUTS["phone_case_001"])


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({}, []),
        ({"material": None}, []),
        ({"compatibility": []}, []),
        ({"category": None}, ["category"]),
        ({"summary": "  "}, ["summary"]),
        ({"compatibility": "Model X"}, ["compatibility"]),
        ({"quality_signals": ["ok", 3]}, ["quality_signals"]),
        ({"price": 10}, ["price"]),
    ],
)
def test_contract_violations_name_the_invalid_fields(change: dict, expected: list) -> None:
    assert genai.contract_violations({**_valid_features(), **change}) == expected


def test_contract_violations_reject_missing_fields_and_other_types() -> None:
    features = _valid_features()
    del features["summary"]
    assert genai.contract_violations(features) == ["summary"]
    assert len(genai.contract_violations(["not", "an", "object"])) == 9


def test_unsupported_values_use_literal_comparison() -> None:
    features = {
        "category": "Not compared",
        "material": "Couro Sintetico",
        "quality_signals": ["costura reforçada"],
        "security_features": ["bloqueio RFID"],
        "target_use_cases": ["not compared"],
    }
    found = genai.unsupported_values(features, "Couro sintético, com costura reforçada.")
    assert found == {"security_features": ["bloqueio RFID"]}


def test_model_answer_outside_the_contract_is_not_saved(monkeypatch) -> None:
    df = pd.DataFrame({"source_id": ["p1"], "title": ["T"], "product_description": ["D"]})
    monkeypatch.setattr(genai, "call_openai", lambda *_a, **_k: {"category": "Case"})
    with pytest.raises(ValueError, match="p1.*summary"):
        genai.extract_features(df, mode="openai", model="demo-model")

    monkeypatch.setattr(genai, "call_openai", lambda *_a, **_k: _valid_features())
    results = genai.extract_features(df, mode="openai", model="demo-model")
    assert results[0].extraction_mode == "openai_api"


@pytest.mark.parametrize("locale", ["pt-BR", "en-US"])
def test_public_page_shows_the_result_of_each_check(monkeypatch, locale: str) -> None:
    from streamlit.testing.v1 import AppTest

    def render(locale: str) -> None:
        from app.views.genai_insights import render_genai_insights

        render_genai_insights(locale)

    def refuse(*_args, **_kwargs):
        raise AssertionError("the public page must not call a model")

    monkeypatch.setenv("GAP_PUBLIC_DEMO_MODE", "true")
    monkeypatch.setattr(genai, "call_openai", refuse)
    app = AppTest.from_function(render, args=(locale,)).run()
    for index, kind in enumerate(("success", "warning", "error")):
        app.session_state["genai_scenario"] = index
        app.run()
        assert not app.exception
        shown = [len(app.success), len(app.warning), len(app.error)]
        assert shown == [int(kind == name) for name in ("success", "warning", "error")]
    # Nothing is reported as found in the text when the format is rejected.
    assert not app.table[0].value.iloc[:, 2].isin(["Está no texto", "In the text"]).any()


def test_saved_payload_marks_values_without_support(tmp_path: Path) -> None:
    item = genai.ExtractionResult(
        source_id="p1",
        title="Capa",
        product_description="Costura reforçada",
        features={"quality_signals": ["costura reforçada"], "security_features": ["RFID"]},
        extraction_mode="reference",
        model_name="demo",
    )
    path = tmp_path / "features.jsonl"
    genai.write_jsonl([item], path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["needs_review"] == {"security_features": ["RFID"]}


def test_numeric_ids_are_listed_for_review(tmp_path: Path, monkeypatch, capsys) -> None:
    source = tmp_path / "products.csv"
    source.write_text(
        "source_id,title,product_description\n101,Capa,Costura simples\n", encoding="utf-8"
    )
    answer = {**_valid_features(), "security_features": ["bloqueio RFID"]}
    monkeypatch.setattr(genai, "call_openai", lambda *_a, **_k: answer)
    csv_path, jsonl_path = tmp_path / "out.csv", tmp_path / "out.jsonl"
    monkeypatch.setattr(
        sys, "argv",
        ["genai", "--input", str(source), "--output-csv", str(csv_path),
         "--output-jsonl", str(jsonl_path), "--mode", "openai"],
    )
    genai.main()
    assert "para revisão: 101" in capsys.readouterr().out
    assert json.loads(jsonl_path.read_text(encoding="utf-8"))["source_id"] == 101
