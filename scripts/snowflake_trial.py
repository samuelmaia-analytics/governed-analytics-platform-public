"""Test the Snowflake connector on a trial account. See sql/snowflake/README.md.

``prepare`` creates a key and the setup SQL. ``run`` signs in with the read-only
role, checks it and saves the evidence. Neither puts secrets in the repository.
"""

from __future__ import annotations

import argparse
import getpass
import json
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.olist_totals import load_totals  # noqa: E402
from src.snowflake_connector import (  # noqa: E402
    SnowflakeConfig,
    SnowflakeConnector,
    read_only_violation,
)

SQL_DIR = ROOT / "sql/snowflake"
KEY_FILE, SETUP_FILE, EVIDENCE_FILE = "gap_trial_key.p8", "setup.sql", "evidence.json"
TABLES = {"monthly_region": "monthly", "customer_state": "customer_states"}
COLUMNS = {
    "monthly_region": ("month", "region", "orders", "items", "gmv", "evaluable", "late"),
    "customer_state": ("state", "orders", "items", "gmv", "evaluable", "late"),
}
# It would change no row even if the role allowed it.
WRITE_ATTEMPT = "INSERT INTO customer_state SELECT * FROM customer_state WHERE 1 = 0"
_INSUFFICIENT_PRIVILEGES = 3001


def authorized_totals() -> dict[str, Any]:
    totals = load_totals()
    if totals is None:
        raise SystemExit("The Olist totals are not authorized for this use.")
    return totals


def _literal(value: object) -> str:
    return "'" + value.replace("'", "''") + "'" if isinstance(value, str) else str(value)


def data_sql(totals: dict[str, Any]) -> str:
    statements = []
    for table, key in TABLES.items():
        columns = COLUMNS[table]
        rows = ",\n".join(
            "  (" + ", ".join(_literal(row[column]) for column in columns) + ")"
            for row in totals[key]
        )
        statements.append(f"INSERT INTO {table} ({', '.join(columns)}) VALUES\n{rows};")
    return "\n\n".join(statements)


def setup_sql(totals: dict[str, Any], public_key: str) -> str:
    template = (SQL_DIR / "setup.sql").read_text(encoding="utf-8")
    return template.replace("-- {{DATA}}", data_sql(totals)).replace(
        "{{PUBLIC_KEY}}", public_key
    )


def outside_repository(folder: Path) -> Path:
    folder = folder.resolve()
    if folder == ROOT or ROOT in folder.parents:
        raise SystemExit("Choose a folder outside the repository: it receives a private key.")
    return folder


def write_key(path: Path, passphrase: str) -> str:
    """Save a new encrypted private key and return the public one."""
    # Installed with the snowflake extra only, so the checks above do not need it.
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    try:
        with path.open("xb") as stream:
            stream.write(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.BestAvailableEncryption(passphrase.encode()),
                )
            )
    except FileExistsError:
        raise SystemExit(f"{path.name} already exists in this folder; nothing changed.") from None
    pem = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return "".join(pem.decode().splitlines()[1:-1])


def prepare(folder: Path, passphrase: str) -> None:
    folder = outside_repository(folder)
    if len(passphrase) < 12:
        raise SystemExit("Use a passphrase with at least 12 characters.")
    sql = setup_sql(authorized_totals(), "{{PUBLIC_KEY}}")
    folder.mkdir(parents=True, exist_ok=True)
    body = write_key(folder / KEY_FILE, passphrase)
    (folder / SETUP_FILE).write_text(sql.replace("{{PUBLIC_KEY}}", body), encoding="utf-8")
    (folder / "teardown.sql").write_text(
        (SQL_DIR / "teardown.sql").read_text(encoding="utf-8"), encoding="utf-8"
    )


def role_refuses_write(connector: SnowflakeConnector, sql: str) -> tuple[bool, str]:
    """Skip the GAP guard on purpose, to test the role alone."""
    try:
        connector.query(sql)
    except Exception as exc:
        code = getattr(exc, "errno", None)
        return code == _INSUFFICIENT_PRIVILEGES, f"error {code}"
    return False, "the role accepted a write command"


class Checks:
    """Runs each check, even after a failure, and keeps the results."""

    def __init__(self) -> None:
        self.results: list[dict[str, Any]] = []

    def __call__(self, name: str, action: Callable[[], tuple[bool, str]]) -> None:
        start = time.perf_counter()
        try:
            passed, detail = action()
        except Exception as exc:
            # The message may name the account or the user, so only the type is kept.
            passed, detail = False, f"{type(exc).__name__} {getattr(exc, 'errno', '')}".strip()
        self.results.append(
            {
                "check": name,
                "passed": bool(passed),
                "detail": detail,
                "duration_ms": round((time.perf_counter() - start) * 1000),
            }
        )


def collect_evidence(connector: SnowflakeConnector, totals: dict[str, Any]) -> dict[str, Any]:
    check = Checks()

    def role() -> tuple[bool, str]:
        value = str(connector.query("SELECT CURRENT_ROLE()").iloc[0, 0])
        return value == "GAP_READER", value

    def privileges() -> tuple[bool, str]:
        grants = connector.query("SHOW GRANTS TO ROLE gap_reader")
        found = sorted(set(grants["privilege"]))
        return found == ["SELECT", "USAGE"], ", ".join(found)

    def tables() -> tuple[bool, str]:
        names = sorted(str(table["table"]).lower() for table in connector.list_tables())
        return names == sorted(TABLES), ", ".join(names)

    def reconcile(table: str) -> tuple[bool, str]:
        columns = ("orders", "items", "gmv", "evaluable", "late")
        select = ", ".join(f"SUM({column})" for column in columns)
        row = connector.query(f"SELECT COUNT(*), {select} FROM {table}").iloc[0]
        source = totals[TABLES[table]]
        expected = [len(source), *(sum(item[column] for item in source) for column in columns)]
        same = all(
            round(float(value), 2) == round(float(target), 2)
            for value, target in zip(row, expected, strict=True)
        )
        return same, f"{int(row.iloc[0])} rows, {int(row.iloc[1])} orders"

    def guard() -> tuple[bool, str]:
        reason = read_only_violation(WRITE_ATTEMPT)
        return reason is not None, str(reason)

    check("Signed in with the read-only role", role)
    check("Role has only USAGE and SELECT", privileges)
    check("Connector lists the tables", tables)
    for table in TABLES:
        check(f"Totals of {table} match the approved file", partial(reconcile, table))
    check("GAP guard refuses a write command", guard)
    check("Role refuses a write command", lambda: role_refuses_write(connector, WRITE_ATTEMPT))
    health = connector.health_check()
    return {
        "recorded_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "snowflake_version": health.get("snowflake_version"),
        "note": "Durations include the network. No account, user or key is included.",
        "checks": check.results,
    }


def run(folder: Path, account: str, passphrase: str) -> bool:
    folder = outside_repository(folder)
    totals = authorized_totals()
    connector = connect(account, "READER", "DEMO", folder / KEY_FILE, passphrase)
    try:
        evidence = collect_evidence(connector, totals)
    finally:
        connector.close()
    return save_evidence(folder / EVIDENCE_FILE, evidence)


def connect(
    account: str, who: str, schema: str, key: Path, passphrase: str
) -> SnowflakeConnector:
    config = SnowflakeConfig(
        account=account,
        user=f"GAP_TRIAL_{who}",
        password="",
        warehouse="GAP_TRIAL_WH",
        database="GAP_TRIAL",
        schema=schema,
        role=f"GAP_{who}",
        private_key_file=str(key),
        private_key_passphrase=passphrase,
    )
    connector = SnowflakeConnector(config)
    try:
        connector.connect()
    except Exception as exc:
        code = getattr(exc, "errno", "")
        raise SystemExit(f"Could not connect: {type(exc).__name__} {code}".strip()) from None
    return connector


def save_evidence(path: Path, evidence: dict[str, Any]) -> bool:
    path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for item in evidence["checks"]:
        result = "PASS" if item["passed"] else "FAIL"
        print(f"{result}  {item['check']} ({item['detail']}, {item['duration_ms']} ms)")
    return all(item["passed"] for item in evidence["checks"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "run"):
        command = commands.add_parser(name)
        command.add_argument("--folder", type=Path, required=True)
        if name == "run":
            command.add_argument("--account", required=True)
    args = parser.parse_args()
    # The passphrase is typed, so it does not stay in the terminal history.
    passphrase = getpass.getpass("Key passphrase: ")
    if args.command == "prepare":
        if getpass.getpass("Repeat it: ") != passphrase:
            raise SystemExit("The passphrases are different; nothing was created.")
        prepare(args.folder, passphrase)
        print(f"Created in {args.folder}: {KEY_FILE}, {SETUP_FILE} and teardown.sql.")
        return 0
    return 0 if run(args.folder, args.account, passphrase) else 1


if __name__ == "__main__":
    raise SystemExit(main())
