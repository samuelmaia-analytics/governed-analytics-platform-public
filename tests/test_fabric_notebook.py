from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import duckdb
import pandas as pd
import pytest

from tests.synthetic_olist_totals import authorized_synthetic_totals

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import fabric_olist  # noqa: E402

NOTEBOOK = json.loads((ROOT / "fabric/gap_olist.ipynb").read_text(encoding="utf-8"))
CELLS = ["".join(c["source"]) for c in NOTEBOOK["cells"] if c["cell_type"] == "code"]
PARAMETERS: dict[str, str] = {}
DATES = ("2017-05-01 10:00:00", "2017-05-05 10:00:00", "2017-05-20 00:00:00")


class FakeSpark:
    """Runs the notebook SQL in DuckDB. ``approved`` replaces the final totals."""

    def __init__(self, folder: Path, approved: dict[str, Any] | None = None) -> None:
        self.database, self.folder, self.approved = duckdb.connect(), folder, approved
        self.writes: set[tuple[str, str]] = set()
        self.read = SimpleNamespace(schema=lambda schema: SimpleNamespace(csv=self._csv(schema)))

    def _csv(self, schema: str) -> Any:
        def csv(path: str, header: bool) -> Any:
            names = re.findall(r"(\w+) (?:INT|STRING)", schema)
            frame = pd.read_csv(self.folder / Path(path).name, dtype=str)
            # Spark applies the schema by position, so the order must be the same.
            assert header and list(frame.columns) == names
            return SimpleNamespace(write=self._writer(frame, schema))

        return csv

    def _writer(self, frame: pd.DataFrame, schema: str) -> Any:
        def save(kind: str, mode: str, table: str) -> None:
            self.writes.add((kind, mode))
            self.database.execute(f"CREATE OR REPLACE TABLE {table} ({schema})")
            self.database.register("sent", frame)
            self.database.execute(f"INSERT INTO {table} SELECT * FROM sent")

        return SimpleNamespace(
            format=lambda kind: SimpleNamespace(
                mode=lambda mode: SimpleNamespace(saveAsTable=lambda table: save(kind, mode, table))
            )
        )

    def sql(self, query: str) -> Any:
        rows = self.database.execute(query).fetchall()
        name = re.match(r"CREATE OR REPLACE TABLE (monthly_region|customer_state) ", query)
        if name and self.approved:
            key = {"monthly_region": "monthly", "customer_state": "customer_states"}[name[1]]
            self.database.register("approved", pd.DataFrame(self.approved[key]))
            self.database.execute(f"CREATE OR REPLACE TABLE {name[1]} AS SELECT * FROM approved")
        return SimpleNamespace(collect=lambda: rows)


@pytest.fixture(autouse=True)
def totals(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    monkeypatch.delenv("GAP_PUBLIC_REVOCATIONS_PATH", raising=False)
    root = tmp_path_factory.mktemp("totals")
    loaded, digest = authorized_synthetic_totals(root)
    monkeypatch.setattr(fabric_olist, "ROOT", root)
    monkeypatch.setattr(fabric_olist, "authorized_totals", lambda: loaded)
    # The notebook accepts only the approved real file, so the test replaces its SHA-256.
    monkeypatch.setitem(PARAMETERS, "APPROVED_SHA256", digest)
    return loaded


@pytest.fixture
def files(tmp_path: Path) -> Path:
    """Small files with the names and the extra columns of the real ones."""
    source = tmp_path / "source"
    source.mkdir()
    orders = [("a", "c1", "delivered", *DATES), ("b", "c2", "delivered", *DATES)]
    items = [("a", "1", "p", "s", "10.10", "1.05"), ("b", "1", "p", "s", "-1", "1")]
    rows = {"orders": orders, "order_items": items, "customers": [("c1", "SP"), ("c2", "AM")]}
    from snowflake_olist import SOURCES

    for table, (name, columns) in SOURCES.items():
        frame = pd.DataFrame(rows[table], columns=list(columns))
        frame.assign(customer_city="SECRET_CITY").to_csv(source / name, index=False)
    fabric_olist.prepare(source, tmp_path / "files")
    return tmp_path / "files"


def _run(folder: Path, spark: FakeSpark, model: str = "") -> dict[str, Any]:
    scope: dict[str, Any] = {"spark": spark}
    for number, cell in enumerate(CELLS):
        exec(compile(cell, f"cell_{number}", "exec"), scope)
        if number == 0:
            scope.update(FILES=folder, SEMANTIC_MODEL=model, **PARAMETERS)
    return _evidence(folder)


def _evidence(folder: Path) -> dict[str, Any]:
    text = (folder / "gap_fabric_evidence.json").read_text(encoding="utf-8")
    return dict(json.loads(text))


def test_prepare_writes_only_what_the_notebook_needs(files: Path) -> None:
    assert {path.name for path in files.iterdir()} == {
        "orders.csv", "order_items.csv", "customers.csv", "olist_transform.sql",
        "olist_totals_v1.json",
    }
    assert "SECRET_CITY" not in (files / "customers.csv").read_text(encoding="utf-8")
    sql = (files / "olist_transform.sql").read_text(encoding="utf-8")
    code = re.sub(r"--.*", "", sql)
    assert "olist_" not in code and "VARCHAR" not in code


def test_notebook_runs_twice_and_does_not_repeat_rows(files: Path, totals: dict[str, Any]) -> None:
    spark = FakeSpark(files, totals)
    for _ in range(2):
        evidence = _run(files, spark)
        assert [item["passed"] for item in evidence["checks"]] == [True] * 5
    assert spark.writes == {("delta", "overwrite")}
    assert evidence["checks"][2]["detail"] == "1 kept, 1 in Quarantine"
    assert evidence["power_bi_checked"] is False


def test_different_totals_fail_and_are_recorded(files: Path) -> None:
    # Without the approved totals, the two small orders cannot match.
    with pytest.raises(ValueError, match="Failed: Every value of monthly_region"):
        _run(files, FakeSpark(files))
    passed = [item["passed"] for item in _evidence(files)["checks"]]
    assert passed == [True, True, True, False, False]


def test_an_sql_error_is_recorded_without_its_message(files: Path) -> None:
    (files / "olist_transform.sql").write_text("SELECT * FROM SECRET_WORKSPACE", encoding="utf-8")
    with pytest.raises(ValueError, match="Rules and totals"):
        _run(files, FakeSpark(files))
    assert "SECRET_WORKSPACE" not in json.dumps(_evidence(files))


@pytest.mark.parametrize("name", ["orders.csv", "olist_totals_v1.json"])
def test_nothing_is_loaded_with_a_missing_or_changed_file(files: Path, name: str) -> None:
    spark = FakeSpark(files)
    if name.endswith(".csv"):
        (files / name).unlink()
    else:
        (files / name).write_bytes((files / name).read_bytes() + b"\n")
    with pytest.raises((FileNotFoundError, ValueError), match="[Nn]othing was loaded"):
        _run(files, spark)
    assert spark.writes == set()


@pytest.mark.parametrize("difference", [0, 0.01])
def test_power_bi_measures_are_compared(
    files: Path, totals: dict[str, Any], monkeypatch: pytest.MonkeyPatch, difference: float
) -> None:
    sums = {
        name: sum(item[name] for item in totals["monthly"])
        for name in ("orders", "gmv", "late", "evaluable")
    }
    queries: list[str] = []

    def evaluate_dax(model: str, query: str) -> pd.DataFrame:
        queries.append(query)
        rate = sums["late"] / sums["evaluable"]
        return pd.DataFrame([[sums["orders"], sums["gmv"] + difference, rate]])

    fabric = SimpleNamespace(evaluate_dax=evaluate_dax)
    monkeypatch.setitem(sys.modules, "sempy", SimpleNamespace(fabric=fabric))
    monkeypatch.setitem(sys.modules, "sempy.fabric", fabric)
    if difference:
        with pytest.raises(ValueError, match="Power BI measures"):
            _run(files, FakeSpark(files, totals), model="GAP")
    else:
        assert _run(files, FakeSpark(files, totals), model="GAP")["power_bi_checked"] is True
    # The query uses exactly the measures of measures.dax.
    dax = (ROOT / "fabric/measures.dax").read_text(encoding="utf-8")
    assert re.findall(r"\[([^\]]+)\]", queries[0]) == re.findall(r"^([A-Z][\w ]*?) = ", dax, re.M)


def test_notebook_has_no_saved_output() -> None:
    assert all(
        cell["outputs"] == [] and cell["execution_count"] is None
        for cell in NOTEBOOK["cells"]
        if cell["cell_type"] == "code"
    )
