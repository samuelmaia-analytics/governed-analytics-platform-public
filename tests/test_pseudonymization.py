from __future__ import annotations

import hashlib
import importlib.util
import re
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from scripts import run_governance_pipeline as runner
from src import pseudonymization
from src.publish_components.transformation import pseudonymize

ROOT = Path(__file__).resolve().parents[1]
KEY = pseudonymization.KEY_VARIABLE


@pytest.fixture
def without_env_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pseudonymization, "load_dotenv", lambda *_args: False)


def _unkeyed(value: str, prefix: str) -> str:
    return f"{prefix}_{hashlib.sha256(f'{prefix}:{value}'.encode()).hexdigest()[:16]}"


def test_pseudonym_cannot_be_recomputed_without_the_key() -> None:
    assert pseudonymize("abc", "order_id") != _unkeyed("abc", "order_id")


def test_pseudonym_is_stable_per_key_and_changes_with_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(KEY, "a" * 32)
    first = pseudonymize("abc", "order_id")
    assert pseudonymize("abc", "order_id") == first
    assert pseudonymize("abc", "customer_id") != first
    monkeypatch.setenv(KEY, "b" * 32)
    assert pseudonymize("abc", "order_id") != first


@pytest.mark.parametrize("value", [None, "", "   ", "a" * 31, "a" * 31 + "   "])
def test_missing_or_short_key_stops_without_fallback(
    value: str | None, monkeypatch: pytest.MonkeyPatch, without_env_file: None
) -> None:
    if value is None:
        monkeypatch.delenv(KEY)
    else:
        monkeypatch.setenv(KEY, value)
    with pytest.raises(RuntimeError, match=KEY) as error:
        pseudonymize("abc", "order_id")
    if value and value.strip():
        assert value.strip() not in str(error.value)


@pytest.mark.parametrize("step", ["publish", "bi"])
def test_pipeline_refuses_before_opening_a_run_without_the_key(
    step: str, monkeypatch: pytest.MonkeyPatch, without_env_file: None
) -> None:
    monkeypatch.delenv(KEY)
    monkeypatch.setattr("sys.argv", ["run", "--steps", "build", "quality", step])
    monkeypatch.setattr(runner, "load_config", lambda _path: {})
    monkeypatch.setattr(
        runner, "start_pipeline_run", lambda **_kwargs: pytest.fail("run opened")
    )
    with pytest.raises(RuntimeError, match=KEY):
        runner.main()


def test_dbt_function_matches_python_and_keeps_nulls() -> None:
    path = ROOT / "dbt/udf/gap_pseudonymization.py"
    spec = importlib.util.spec_from_file_location("gap_pseudonymization", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with duckdb.connect() as connection:
        module.Plugin(name="gap", plugin_config={}).configure_connection(connection)
        row = connection.execute(
            "select gap_pseudonymize('ação-1', 'order_id'), "
            "gap_pseudonymize(null::varchar, 'order_id')"
        ).fetchone()
    assert row == (pseudonymize("ação-1", "order_id"), None)
    assert pseudonymize(None, "order_id") is pd.NA


def test_dbt_project_has_no_unkeyed_identifier_hash() -> None:
    offenders = [
        path.name
        for path in (ROOT / "dbt").rglob("*.sql")
        if "target" not in path.parts
        and re.search(r"\b(sha\d+|md5|hash)\s*\(", path.read_text("utf-8"), re.I)
    ]
    assert offenders == []
