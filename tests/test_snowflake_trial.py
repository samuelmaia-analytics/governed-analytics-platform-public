from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import duckdb
import pandas as pd
import pytest

from src.snowflake_connector import (
    SnowflakeConfig,
    SnowflakeConnector,
    read_only_violation,
)
from tests.synthetic_olist_totals import authorized_synthetic_totals

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("snowflake_trial", ROOT / "scripts/snowflake_trial.py")
assert _spec and _spec.loader
trial = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(trial)


class NotSupportedError(Exception):
    """Same name as the error that connector 4.x raises for SHOW results."""


class AccessError(Exception):
    errno = 3001


class FakeCursor:
    """Answers like Snowflake, with the setup data loaded into DuckDB."""

    def __init__(self, database: duckdb.DuckDBPyConnection, state: SimpleNamespace) -> None:
        self.database, self.state = database, state
        self.frame, self.is_show = pd.DataFrame(), False
        self.description: list[tuple[str]] = []

    def execute(self, sql: str) -> None:
        self.is_show = sql.startswith("SHOW")
        if sql.startswith("SHOW GRANTS"):
            self.frame = pd.DataFrame({"privilege": self.state.privileges})
        elif sql.startswith("SHOW TABLES"):
            self.frame = pd.DataFrame({"name": ["CUSTOMER_STATE", "MONTHLY_REGION"]})
        elif sql.startswith("INSERT") and not self.state.can_write:
            raise AccessError("Insufficient privileges for user SECRET_USER")
        elif "CURRENT_ROLE" in sql:
            self.frame = pd.DataFrame({"R": ["GAP_READER"]})
        elif "CURRENT_VERSION" in sql:
            self.frame = pd.DataFrame({"V": ["9.0"]})
        else:
            self.frame = self.database.execute(sql).df()
        self.description = [(name,) for name in self.frame.columns]

    def fetch_pandas_all(self) -> pd.DataFrame:
        if self.is_show:
            raise NotSupportedError
        return self.frame

    def fetchall(self) -> list[tuple[Any, ...]]:
        return list(self.frame.itertuples(index=False, name=None))

    def fetchone(self) -> tuple[Any, ...]:
        return self.fetchall()[0]

    def close(self) -> None:
        pass


@pytest.fixture(autouse=True)
def totals(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    monkeypatch.delenv("GAP_PUBLIC_REVOCATIONS_PATH", raising=False)
    loaded, _digest = authorized_synthetic_totals(tmp_path_factory.mktemp("totals"))
    monkeypatch.setattr(trial, "load_totals", lambda: loaded)
    return loaded


def _connector(totals: dict[str, Any], **state: Any) -> SnowflakeConnector:
    database = duckdb.connect()
    sql = trial.setup_sql(totals, "KEY")
    for statement in re.findall(r"^(?:CREATE TABLE|INSERT INTO).*?;", sql, re.DOTALL | re.MULTILINE):
        database.execute(statement)
    status = SimpleNamespace(privileges=["USAGE", "USAGE", "SELECT"], can_write=False)
    status.__dict__.update(state)
    connector = SnowflakeConnector(SnowflakeConfig("ACCOUNT", "USER", "", "WH", "DB", "SC"))
    connector._conn = SimpleNamespace(
        cursor=lambda: FakeCursor(database, status), close=lambda: None
    )
    return connector


def test_evidence_passes_and_has_no_account_or_user(totals: dict[str, Any]) -> None:
    evidence = trial.collect_evidence(_connector(totals), totals)
    assert [item["check"] for item in evidence["checks"] if not item["passed"]] == []
    assert len(evidence["checks"]) == 7
    text = json.dumps(evidence)
    assert "ACCOUNT" not in text and "SECRET_USER" not in text


def test_evidence_fails_when_the_role_can_write(totals: dict[str, Any]) -> None:
    connector = _connector(totals, privileges=["USAGE", "SELECT", "INSERT"], can_write=True)
    failed = {
        item["check"]
        for item in trial.collect_evidence(connector, totals)["checks"]
        if not item["passed"]
    }
    assert failed == {"Role has only USAGE and SELECT", "Role refuses a write command"}


def test_evidence_fails_when_the_totals_differ(totals: dict[str, Any]) -> None:
    connector = _connector(totals)
    changed = json.loads(json.dumps(totals))
    changed["monthly"][0]["gmv"] += 0.01
    failed = [
        item["check"]
        for item in trial.collect_evidence(connector, changed)["checks"]
        if not item["passed"]
    ]
    assert failed == ["Totals of monthly_region match the approved file"]


def test_the_write_attempt_is_blocked_by_the_guard_and_changes_no_row() -> None:
    assert read_only_violation(trial.WRITE_ATTEMPT) is not None
    assert "WHERE 1 = 0" in trial.WRITE_ATTEMPT


def test_setup_limits_cost_and_grants_only_reading() -> None:
    sql = (ROOT / "sql/snowflake/setup.sql").read_text(encoding="utf-8")
    assert "WAREHOUSE_SIZE = 'XSMALL'" in sql and "SUSPEND_IMMEDIATE" in sql
    assert "RESOURCE_MONITOR = gap_trial_monitor" in sql and "TYPE = SERVICE" in sql
    grants = re.findall(r"^GRANT (\w+) .*TO ROLE gap_reader;", sql, re.MULTILINE)
    assert set(grants) == {"USAGE", "SELECT"}
    # An Adaptive warehouse refuses this command, and the others suspend on their own.
    assert "AUTO_SUSPEND = 60" in sql and not re.search(r"^ALTER WAREHOUSE", sql, re.MULTILINE)
    # Every object created by the setup files is removed by the teardown.
    sql += (ROOT / "sql/snowflake/olist_setup.sql").read_text(encoding="utf-8")
    created = re.findall(r"^CREATE (USER|ROLE|DATABASE|WAREHOUSE|RESOURCE MONITOR) (\w+)", sql, re.MULTILINE)
    teardown = (ROOT / "sql/snowflake/teardown.sql").read_text(encoding="utf-8")
    dropped = re.findall(r"^DROP ([A-Z ]+?) IF EXISTS (\w+);", teardown, re.MULTILINE)
    assert sorted(created) == sorted(dropped)


def test_prepare_creates_an_encrypted_key_and_never_replaces_it(tmp_path: Path) -> None:
    pytest.importorskip("cryptography")
    from cryptography.hazmat.primitives import serialization

    trial.prepare(tmp_path, "a long passphrase")
    pem = (tmp_path / trial.KEY_FILE).read_bytes()
    assert b"BEGIN ENCRYPTED PRIVATE KEY" in pem
    key = serialization.load_pem_private_key(pem, b"a long passphrase")
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    sql = (tmp_path / trial.SETUP_FILE).read_text(encoding="utf-8")
    assert "".join(public.decode().splitlines()[1:-1]) in sql
    assert "{{" not in sql and "PRIVATE KEY" not in sql
    with pytest.raises(SystemExit, match="already exists"):
        trial.prepare(tmp_path, "another passphrase")
    assert (tmp_path / trial.KEY_FILE).read_bytes() == pem


def test_prepare_refuses_the_repository_and_a_short_passphrase(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="outside the repository"):
        trial.prepare(ROOT / "data", "a long passphrase")
    with pytest.raises(SystemExit, match="12 characters"):
        trial.prepare(tmp_path / "new", "short")
    assert not (tmp_path / "new").exists()


def test_run_uses_the_key_and_hides_the_connection_error(tmp_path: Path) -> None:
    calls: dict[str, Any] = {}

    def connect(**kwargs: Any) -> None:
        calls.update(kwargs)
        raise AccessError("account SECRET_ACCOUNT refused")

    module = SimpleNamespace(connect=connect)
    with (
        patch.dict(
            sys.modules,
            {"snowflake": SimpleNamespace(connector=module), "snowflake.connector": module},
        ),
        pytest.raises(SystemExit) as error,
    ):
        trial.run(tmp_path, "SECRET_ACCOUNT", "a long passphrase")
    assert str(error.value) == "Could not connect: AccessError 3001"
    assert calls["private_key_file"].endswith(trial.KEY_FILE)
    assert calls["private_key_file_pwd"] == "a long passphrase"
    assert "password" not in calls


def test_config_accepts_a_key_and_does_not_print_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("ACCOUNT", "USER", "WAREHOUSE", "DATABASE", "SCHEMA"):
        monkeypatch.setenv(f"SNOWFLAKE_{name}", "value")
    monkeypatch.delenv("SNOWFLAKE_PASSWORD", raising=False)
    monkeypatch.delenv("SNOWFLAKE_PRIVATE_KEY_FILE", raising=False)
    with pytest.raises(EnvironmentError, match="PRIVATE_KEY_FILE or SNOWFLAKE_PASSWORD"):
        SnowflakeConfig.from_env()
    monkeypatch.setenv("SNOWFLAKE_PRIVATE_KEY_FILE", "key.p8")
    monkeypatch.setenv("SNOWFLAKE_PRIVATE_KEY_PASSPHRASE", "hidden-passphrase")
    config = SnowflakeConfig.from_env()
    assert config.private_key_file == "key.p8"
    assert "hidden-passphrase" not in repr(config)
