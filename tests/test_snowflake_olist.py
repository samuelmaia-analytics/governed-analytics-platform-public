from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import duckdb
import pandas as pd
import pytest

from src.analytics.olist.cleaning import (
    clean_customers,
    clean_order_items,
    clean_orders,
)
from src.analytics.olist.transformations import remove_obvious_inconsistencies
from src.olist_totals import REGIONS, _delivery_states
from tests.synthetic_olist_totals import authorized_synthetic_totals

ROOT = Path(__file__).resolve().parents[1]


def _script(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, ROOT / f"scripts/{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


trial, olist = _script("snowflake_trial"), _script("snowflake_olist")

GOOD = ("2017-05-01 10:00:00", "2017-05-05 10:00:00", "2017-05-20 00:00:00")
# order, customer, status, purchase, delivery, estimate
ORDERS = [
    ("on_time", "c1", "delivered", *GOOD),
    ("late", "c2", "delivered", "2017-05-01 10:00:00", "2017-05-20 08:00:00", "2017-05-20 00:00:00"),
    ("late", "c2", "delivered", *GOOD),
    ("canceled", "c1", "canceled", *GOOD),
    ("no_delivery", "c1", "delivered", "2017-05-01 10:00:00", None, "2017-05-20 00:00:00"),
    ("no_purchase", "c1", "delivered", None, "2017-05-05 10:00:00", "2017-05-20 00:00:00"),
    ("bad_purchase", "c1", "delivered", "not a date", "2017-05-05 10:00:00", "2017-05-20 00:00:00"),
    ("backwards", "c1", "delivered", "2017-05-09 10:00:00", "2017-05-05 10:00:00", "2017-05-20 00:00:00"),
    ("old_estimate", "c1", "delivered", "2017-05-01 10:00:00", "2017-05-05 10:00:00", "2017-04-20 00:00:00"),
    ("no_customer", None, "delivered", *GOOD),
]
# order, item, product, seller, price, freight
ITEMS = [
    *((order, "1", "p", "s", "10.10", "1.05") for order in dict.fromkeys(row[0] for row in ORDERS)),
    ("on_time", "2", "p", "s", "5.00", None),
    ("on_time", "2", "p", "s", "5.00", None),
    ("on_time", "2", "p", "s", "6.00", None),
    ("on_time", "3", "p", "s", "-1.00", "1.00"),
    ("on_time", "3", "p", "s", "7.00", "1.00"),
    ("on_time", "4", "p", "s", "7.00", "-1.00"),
    ("on_time", "5", None, "s", "7.00", "1.00"),
    ("missing_order", "1", "p", "s", "7.00", "1.00"),
]
CUSTOMERS = [("c1", "SP"), ("c2", "AM"), ("c2", "RJ")]


class NotAuthorized(Exception):
    errno = 2003


class ReadOnly(Exception):
    errno = 3001


class FakeConnector:
    """Runs the same SQL in DuckDB. Files go from PUT to COPY as they do in Snowflake."""

    def __init__(self, database: duckdb.DuckDBPyConnection, reader: bool = False) -> None:
        self.database, self.reader = database, reader
        self.files: dict[str, pd.DataFrame] = {}
        self.sent = ""

    def query(self, sql: str) -> pd.DataFrame:
        if self.reader and "olist_raw" in sql:
            raise NotAuthorized
        if self.reader and not sql.startswith("SELECT"):
            raise ReadOnly
        if sql.startswith("PUT"):
            match = re.search(r"file://(.+/(\w+)\.csv)'", sql)
            assert match
            self.sent += Path(match[1]).read_text(encoding="utf-8")
            self.files[match[2]] = pd.read_csv(match[1], dtype=str)
        elif sql.startswith("COPY"):
            match = re.search(r"INTO (olist_raw\.(\w+)) FROM @olist_raw\.files/\2\.csv\.gz", sql)
            assert match
            self.database.register("sent_file", self.files[match[2]])
            self.database.execute(f"INSERT INTO {match[1]} SELECT * FROM sent_file")
        elif "STAGE" not in sql:
            return self.database.execute(sql).df()
        return pd.DataFrame()

    def health_check(self) -> dict[str, str]:
        return {"snowflake_version": "10.0"}

    def close(self) -> None:
        pass


@pytest.fixture(autouse=True)
def _synthetic_totals(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GAP_PUBLIC_REVOCATIONS_PATH", raising=False)
    totals, _digest = authorized_synthetic_totals(tmp_path_factory.mktemp("totals"))
    monkeypatch.setattr(trial, "load_totals", lambda: totals)


def test_nothing_runs_without_the_approved_totals(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(trial, "load_totals", lambda: None)
    with pytest.raises(SystemExit, match="not authorized"):
        trial.authorized_totals()


@pytest.fixture
def source(tmp_path: Path) -> Path:
    rows = {"orders": ORDERS, "order_items": ITEMS, "customers": CUSTOMERS}
    for table, (name, columns) in olist.SOURCES.items():
        frame = pd.DataFrame(rows[table], columns=list(columns))
        frame.assign(customer_city="SECRET_CITY").to_csv(tmp_path / name, index=False)
    return tmp_path


@pytest.fixture
def database() -> duckdb.DuckDBPyConnection:
    connection = duckdb.connect()
    for name in ("raw", "core", "mart"):
        connection.execute(f"CREATE SCHEMA olist_{name}")
    return connection


def _python_result(source: Path) -> pd.DataFrame:
    """The kept items, by the code that the project uses for the approved totals."""
    frames = {
        table: pd.read_csv(source / name, usecols=list(columns))
        for table, (name, columns) in olist.SOURCES.items()
    }
    items = clean_order_items(frames["order_items"])
    items = items.merge(clean_orders(frames["orders"]), on="order_id", how="left")
    items = items.merge(clean_customers(frames["customers"]), on="customer_id", how="left")
    delivered, purchased = items["order_delivered_customer_date"], items["order_purchase_timestamp"]
    items["delivery_time_days"] = (delivered - purchased).dt.total_seconds()
    items["is_delayed"] = delivered > items["order_estimated_delivery_date"]
    return remove_obvious_inconsistencies(items)


def test_the_sql_gives_the_same_result_as_the_project(
    source: Path, database: duckdb.DuckDBPyConnection
) -> None:
    loader = FakeConnector(database)
    olist.load(loader, olist.read_sources(source))
    olist.transform(loader)
    kept = _python_result(source)
    kept["gmv"] = kept["price"].fillna(0) + kept["freight_value"].fillna(0)
    expected = kept.groupby("order_id").agg(items=("gmv", "size"), gmv=("gmv", "sum"))
    expected["state"] = _delivery_states(kept)
    found = database.execute(
        "SELECT order_id, items, gmv, delivery_state FROM olist_core.orders"
    ).fetchall()
    assert {row[0]: (row[1], round(float(row[2]), 2), row[3]) for row in found} == {
        str(order): (row["items"], round(row["gmv"], 2), row["state"])
        for order, row in expected.iterrows()
    }
    # The test data reaches every delivery result and every rule.
    assert {row[3] for row in found} == {
        "on_time", "late", "not_delivered", "missing_dates", "invalid_dates",
    }
    rules = database.execute("SELECT DISTINCT rule FROM olist_core.quarantine").fetchall()
    assert {rule for (rule,) in rules} == {
        "duplicate", "missing_required_key", "negative_price", "negative_freight",
        "missing_purchase_timestamp", "negative_delivery_duration",
    }


def test_pipeline_conserves_the_rows_and_can_run_again(
    source: Path, database: duckdb.DuckDBPyConnection
) -> None:
    frames, loader = olist.read_sources(source), FakeConnector(database)
    for _ in range(2):
        check = trial.Checks()
        olist.pipeline_checks(check, loader, frames)
        assert [item["passed"] for item in check.results] == [True] * 4
    assert check.results[1]["detail"] == f"orders {len(ORDERS)}, order_items {len(ITEMS)}, customers 3"
    assert "SECRET_CITY" not in loader.sent and "customer_city" not in loader.sent


def test_a_text_price_goes_to_the_quarantine(
    source: Path, database: duckdb.DuckDBPyConnection
) -> None:
    frames, loader = olist.read_sources(source), FakeConnector(database)
    frames["order_items"].loc[0, "price"] = "ten"
    olist.load(loader, frames)
    olist.transform(loader)
    rows = database.execute(
        "SELECT source_row FROM olist_core.quarantine WHERE rule = 'invalid_number'"
    ).fetchall()
    assert rows == [(1,)]


def _approved_mart(database: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    totals: dict[str, Any] = trial.authorized_totals()
    for table, key in trial.TABLES.items():
        database.register("approved", pd.DataFrame(totals[key]))
        columns = ", ".join(trial.COLUMNS[table])
        database.execute(f"CREATE TABLE olist_mart.{table} AS SELECT {columns} FROM approved")
    return totals


def test_reader_checks_pass_with_the_approved_totals(database: duckdb.DuckDBPyConnection) -> None:
    totals, check = _approved_mart(database), trial.Checks()
    olist.reader_checks(check, FakeConnector(database, reader=True), totals)
    assert [item["passed"] for item in check.results] == [True] * 4


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE olist_mart.monthly_region SET late = late + 1 WHERE month = '2017-01' AND region = 'Sul'",
        "INSERT INTO olist_mart.monthly_region SELECT * FROM olist_mart.monthly_region LIMIT 1",
        "DELETE FROM olist_mart.monthly_region WHERE month = '2017-01'",
    ],
)
def test_a_different_total_fails(database: duckdb.DuckDBPyConnection, change: str) -> None:
    totals, check = _approved_mart(database), trial.Checks()
    database.execute(change)
    olist.reader_checks(check, FakeConnector(database, reader=True), totals)
    assert [item["passed"] for item in check.results] == [False, True, True, True]


def test_a_reader_with_too_much_access_fails(
    source: Path, database: duckdb.DuckDBPyConnection
) -> None:
    olist.load(FakeConnector(database), olist.read_sources(source))
    totals, check = _approved_mart(database), trial.Checks()
    olist.reader_checks(check, FakeConnector(database), totals)
    assert [item["passed"] for item in check.results] == [True, True, False, False]


def test_run_uses_one_identity_for_each_role(
    source: Path, tmp_path: Path, database: duckdb.DuckDBPyConnection, monkeypatch: pytest.MonkeyPatch
) -> None:
    used = []

    def connect(account: str, who: str, schema: str, key: Path, passphrase: str) -> FakeConnector:
        used.append((who, schema, key.name))
        return FakeConnector(database, reader=who == "READER")

    monkeypatch.setattr(olist, "connect", connect)
    folder = tmp_path / "out"
    folder.mkdir()
    # The small test files cannot match the approved totals, so the run must fail.
    assert olist.run(folder, source, "SECRET_ACCOUNT", "a long passphrase") is False
    assert used == [
        ("LOADER", "OLIST_RAW", "gap_loader_key.p8"),
        ("READER", "OLIST_MART", "gap_trial_key.p8"),
    ]
    assert "SECRET_ACCOUNT" not in (folder / olist.EVIDENCE_FILE).read_text(encoding="utf-8")


def test_a_missing_file_stops_before_connecting(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="nothing was sent"):
        olist.read_sources(tmp_path)


def test_setup_keeps_the_rows_away_from_the_reader() -> None:
    sql = (ROOT / "sql/snowflake/olist_setup.sql").read_text(encoding="utf-8")
    reader = re.findall(r"^GRANT (.+) TO ROLE gap_reader;", sql, re.MULTILINE)
    assert reader == [
        "USAGE ON SCHEMA gap_trial.olist_mart",
        "SELECT ON FUTURE TABLES IN SCHEMA gap_trial.olist_mart",
    ]
    assert sql.count("CREATE TRANSIENT SCHEMA") == sql.count("RETENTION_TIME_IN_DAYS = 0") == 3
    assert "GRANT ROLE gap_loader TO USER gap_trial_reader" not in sql


def test_regions_are_the_same_as_in_the_dashboard() -> None:
    sql = (ROOT / "sql/snowflake/olist_transform.sql").read_text(encoding="utf-8")
    found = re.findall(r"customer_state IN \((.+?)\) THEN '(.+?)'", sql)
    assert {name: tuple(re.findall(r"\w+", states)) for states, name in found} == REGIONS


def test_prepare_creates_another_key_with_the_same_passphrase(tmp_path: Path) -> None:
    pytest.importorskip("cryptography")
    with pytest.raises(SystemExit, match="snowflake_trial.py prepare first"):
        olist.prepare(tmp_path, "a long passphrase")
    trial.prepare(tmp_path, "a long passphrase")
    with pytest.raises(SystemExit, match="not the passphrase"):
        olist.prepare(tmp_path, "another passphrase")
    assert not (tmp_path / olist.LOADER_KEY_FILE).exists()
    olist.prepare(tmp_path, "a long passphrase")
    first, second = tmp_path / trial.KEY_FILE, tmp_path / olist.LOADER_KEY_FILE
    assert b"ENCRYPTED" in second.read_bytes() and first.read_bytes() != second.read_bytes()
    assert "{{" not in (tmp_path / olist.SETUP_FILE).read_text(encoding="utf-8")
    assert "gap_trial_loader" in (tmp_path / "teardown.sql").read_text(encoding="utf-8")
