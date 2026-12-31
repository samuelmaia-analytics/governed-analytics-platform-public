"""Load the real Olist data into the trial account. See sql/snowflake/README.md.

Only the columns that the totals need leave this computer. Snowflake applies the rules
of the project, and the result is compared with the approved totals.
"""

from __future__ import annotations

import argparse
import getpass
import sys
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from snowflake_trial import (  # noqa: E402
    COLUMNS,
    KEY_FILE,
    SQL_DIR,
    TABLES,
    Checks,
    authorized_totals,
    connect,
    outside_repository,
    role_refuses_write,
    save_evidence,
    write_key,
)

from src.snowflake_connector import SnowflakeConnector  # noqa: E402

LOADER_KEY_FILE, SETUP_FILE = "gap_loader_key.p8", "olist_setup.sql"
EVIDENCE_FILE = "olist_evidence.json"
# No city, postal code, review text or identifier shared by a customer's orders.
SOURCES = {
    "orders": (
        "olist_orders_dataset.csv",
        (
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ),
    ),
    "order_items": (
        "olist_order_items_dataset.csv",
        ("order_id", "order_item_id", "product_id", "seller_id", "price", "freight_value"),
    ),
    "customers": ("olist_customers_dataset.csv", ("customer_id", "customer_state")),
}
MART_WRITE = "INSERT INTO olist_mart.customer_state SELECT * FROM olist_mart.customer_state WHERE 1 = 0"
# "Does not exist or not authorized": Snowflake does not tell one from the other.
_NOT_AUTHORIZED = (2003, 2043, 3001)


def prepare(folder: Path, passphrase: str) -> None:
    from cryptography.hazmat.primitives import serialization

    folder = outside_repository(folder)
    if not (folder / KEY_FILE).is_file():
        raise SystemExit("Run snowflake_trial.py prepare first, with the same folder.")
    try:
        serialization.load_pem_private_key((folder / KEY_FILE).read_bytes(), passphrase.encode())
    except ValueError:
        raise SystemExit("This is not the passphrase of the first key; nothing changed.") from None
    public_key = write_key(folder / LOADER_KEY_FILE, passphrase)
    sql = (SQL_DIR / SETUP_FILE).read_text(encoding="utf-8")
    (folder / SETUP_FILE).write_text(sql.replace("{{PUBLIC_KEY}}", public_key), encoding="utf-8")
    teardown = (SQL_DIR / "teardown.sql").read_text(encoding="utf-8")
    (folder / "teardown.sql").write_text(teardown, encoding="utf-8")


def read_sources(source: Path) -> dict[str, pd.DataFrame]:
    frames = {}
    for table, (name, columns) in SOURCES.items():
        path = source / name
        if not path.is_file():
            raise SystemExit(f"{name} was not found; nothing was sent.")
        frame = pd.read_csv(path, dtype=str, usecols=list(columns))[list(columns)]
        frame.insert(0, "source_row", range(1, len(frame) + 1))
        frames[table] = frame
    return frames


def load(connector: SnowflakeConnector, frames: dict[str, pd.DataFrame]) -> None:
    """Replace the raw tables, so running again does not repeat rows."""
    connector.query("CREATE OR REPLACE TEMPORARY STAGE olist_raw.files")
    with tempfile.TemporaryDirectory() as directory:
        for table, frame in frames.items():
            path = Path(directory) / f"{table}.csv"
            frame.to_csv(path, index=False)
            connector.query(f"PUT 'file://{path.as_posix()}' @olist_raw.files")
            columns = ", ".join(f"{name} VARCHAR" for name in frame.columns[1:])
            connector.query(
                f"CREATE OR REPLACE TABLE olist_raw.{table} (source_row INTEGER, {columns})"
            )
            connector.query(
                f"COPY INTO olist_raw.{table} FROM @olist_raw.files/{table}.csv.gz FILE_FORMAT = "
                "(TYPE = CSV SKIP_HEADER = 1 FIELD_OPTIONALLY_ENCLOSED_BY = '\"' "
                "EMPTY_FIELD_AS_NULL = TRUE) ON_ERROR = ABORT_STATEMENT"
            )


def transform(connector: SnowflakeConnector) -> None:
    text = (SQL_DIR / "olist_transform.sql").read_text(encoding="utf-8")
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("--"))
    for statement in filter(None, (part.strip() for part in code.split(";"))):
        connector.query(statement)


def _count(connector: SnowflakeConnector, sql: str) -> int:
    return int(connector.query(f"SELECT COUNT(*) FROM {sql}").iloc[0, 0])


def pipeline_checks(
    check: Checks, loader: SnowflakeConnector, frames: dict[str, pd.DataFrame]
) -> None:
    def step(action: Callable[[], None], detail: str) -> tuple[bool, str]:
        action()
        return True, detail

    def loaded() -> tuple[bool, str]:
        rows = {table: _count(loader, f"olist_raw.{table}") for table in frames}
        detail = ", ".join(f"{table} {count}" for table, count in rows.items())
        return rows == {table: len(frame) for table, frame in frames.items()}, detail

    def conserved() -> tuple[bool, str]:
        kept = int(loader.query("SELECT COALESCE(SUM(items), 0) FROM olist_core.orders").iloc[0, 0])
        isolated = _count(loader, "olist_core.quarantine WHERE source = 'order_items'")
        return kept + isolated == len(frames["order_items"]), f"{kept} kept, {isolated} in Quarantine"

    check("Files sent and loaded", lambda: step(lambda: load(loader, frames), "3 files"))
    check("Loaded rows match the files", loaded)
    check("Rules and totals ran in Snowflake", lambda: step(lambda: transform(loader), "7 tables"))
    check("Every item is in the result or in the Quarantine", conserved)


def reader_checks(check: Checks, reader: SnowflakeConnector, totals: dict[str, Any]) -> None:
    def reconcile(table: str) -> tuple[bool, str]:
        columns = COLUMNS[table]
        keys = len(columns) - 5
        frame = reader.query(f"SELECT {', '.join(columns)} FROM olist_mart.{table}")

        def index(rows: Any) -> dict[Any, list[float]]:
            return {
                tuple(map(str, row[:keys])): [round(float(value), 2) for value in row[keys:]]
                for row in rows
            }

        found = index(frame.itertuples(index=False, name=None))
        expected = index([row[name] for name in columns] for row in totals[TABLES[table]])
        orders = int(sum(row[0] for row in found.values()))
        # The length also shows a repeated group, which the dictionary would hide.
        return found == expected and len(frame) == len(expected), f"{len(frame)} rows, {orders} orders"

    def raw_is_hidden() -> tuple[bool, str]:
        try:
            _count(reader, "olist_raw.orders")
        except Exception as exc:
            code = getattr(exc, "errno", None)
            return code in _NOT_AUTHORIZED, f"error {code}"
        return False, "the reader can see individual rows"

    for table in TABLES:
        check(f"Every value of {table} matches the approved totals", partial(reconcile, table))
    check("Reader cannot see individual rows", raw_is_hidden)
    check("Reader cannot change the totals", lambda: role_refuses_write(reader, MART_WRITE))


def run(folder: Path, source: Path, account: str, passphrase: str) -> bool:
    folder = outside_repository(folder)
    totals, frames, check = authorized_totals(), read_sources(source), Checks()
    loader = connect(account, "LOADER", "OLIST_RAW", folder / LOADER_KEY_FILE, passphrase)
    try:
        pipeline_checks(check, loader, frames)
    finally:
        loader.close()
    reader = connect(account, "READER", "OLIST_MART", folder / KEY_FILE, passphrase)
    try:
        reader_checks(check, reader, totals)
        version = reader.health_check().get("snowflake_version")
    finally:
        reader.close()
    evidence = {
        "recorded_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "snowflake_version": version,
        "source": "Brazilian E-Commerce Public Dataset by Olist (CC BY-NC-SA 4.0)",
        "note": "Durations include the network. No account, user, key or individual row is included.",
        "checks": check.results,
    }
    return save_evidence(folder / EVIDENCE_FILE, evidence)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "run"):
        command = commands.add_parser(name)
        command.add_argument("--folder", type=Path, required=True)
        if name == "run":
            command.add_argument("--source", type=Path, required=True)
            command.add_argument("--account", required=True)
    args = parser.parse_args()
    # The same passphrase protects both keys. It is typed, so it does not stay in the history.
    passphrase = getpass.getpass("Key passphrase: ")
    if args.command == "prepare":
        prepare(args.folder, passphrase)
        print(f"Created in {args.folder}: {LOADER_KEY_FILE} and {SETUP_FILE}.")
        return 0
    return 0 if run(args.folder, args.source, args.account, passphrase) else 1


if __name__ == "__main__":
    raise SystemExit(main())
