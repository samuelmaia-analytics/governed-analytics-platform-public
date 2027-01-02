from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class SnowflakeConfig:
    account: str
    user: str
    password: str = field(repr=False)
    warehouse: str
    database: str
    schema: str
    role: str = "PUBLIC"
    # Snowflake no longer accepts passwords for service users. The key replaces it.
    private_key_file: str = ""
    private_key_passphrase: str = field(default="", repr=False)

    @classmethod
    def from_env(cls) -> "SnowflakeConfig":
        required = (
            "SNOWFLAKE_ACCOUNT",
            "SNOWFLAKE_USER",
            "SNOWFLAKE_WAREHOUSE",
            "SNOWFLAKE_DATABASE",
            "SNOWFLAKE_SCHEMA",
        )
        missing = [k for k in required if not os.getenv(k)]
        if not (os.getenv("SNOWFLAKE_PRIVATE_KEY_FILE") or os.getenv("SNOWFLAKE_PASSWORD")):
            missing.append("SNOWFLAKE_PRIVATE_KEY_FILE or SNOWFLAKE_PASSWORD")
        if missing:
            raise EnvironmentError(f"Missing Snowflake env vars: {', '.join(missing)}")
        return cls(
            account=os.environ["SNOWFLAKE_ACCOUNT"],
            user=os.environ["SNOWFLAKE_USER"],
            password=os.getenv("SNOWFLAKE_PASSWORD", ""),
            warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
            database=os.environ["SNOWFLAKE_DATABASE"],
            schema=os.environ["SNOWFLAKE_SCHEMA"],
            role=os.getenv("SNOWFLAKE_ROLE", "PUBLIC"),
            private_key_file=os.getenv("SNOWFLAKE_PRIVATE_KEY_FILE", ""),
            private_key_passphrase=os.getenv("SNOWFLAKE_PRIVATE_KEY_PASSPHRASE", ""),
        )


_READ_COMMANDS = frozenset({"SELECT", "WITH", "SHOW", "DESCRIBE", "DESC", "EXPLAIN"})
_WRITE_KEYWORDS = frozenset(
    {
        "INSERT", "UPDATE", "DELETE", "MERGE", "TRUNCATE", "COPY",
        "CREATE", "ALTER", "DROP", "UNDROP", "GRANT", "REVOKE",
        "CALL", "EXECUTE", "PROCEDURE",
    }
)
# INSERT(...) and TRUNCATE(...) are also read-only scalar functions in Snowflake.
_SCALAR_FUNCTIONS = frozenset({"INSERT", "TRUNCATE"})
_SQL_TOKENS = re.compile(
    r"""
    (?P<skip>\s+|--[^\n]*|//[^\n]*|/\*(?:(?!/\*|\*/).)*\*/)
    |(?P<quoted>'(?:[^'\\]|\\.|\'\')*'|"(?:[^"]|"")*"|\$\$.*?\$\$)
    |(?P<word>[A-Za-z_][\w$]*)
    |(?P<open>'|"|\$\$|/\*)
    |(?P<other>->>|.)
    """,
    re.DOTALL | re.VERBOSE,
)


def read_only_violation(sql: str) -> str | None:
    """Return why a statement is not a single read, or None when it is accepted.

    Unknown commands are rejected. This reads text only: it cannot tell what a user
    function does, so the Snowflake role must also be limited to reading.
    """
    tokens: list[tuple[str, str]] = []
    for match in _SQL_TOKENS.finditer(sql):
        kind = match.lastgroup or "other"
        if kind == "open":
            return "unterminated"
        if kind != "skip":
            tokens.append((kind, match.group().upper()))
    while tokens and tokens[-1][1] == ";":
        tokens.pop()
    if not tokens:
        return "empty"
    # "->>" also chains statements in Snowflake.
    if any(kind == "other" and text in {";", "->>"} for kind, text in tokens):
        return "multiple_statements"
    first = next((token for token in tokens if token[1] != "("), tokens[0])
    if first[0] != "word" or first[1] not in _READ_COMMANDS:
        return "not_a_read_command"
    for index, (kind, text) in enumerate(tokens):
        if text.strip('"').startswith("SYSTEM$"):
            return "system_function"
        if kind != "word" or text not in _WRITE_KEYWORDS:
            continue
        is_call = index + 1 < len(tokens) and tokens[index + 1][1] == "("
        if not (is_call and text in _SCALAR_FUNCTIONS):
            return "write_keyword"
    return None


def _is_write_query(sql: str) -> bool:
    return read_only_violation(sql) is not None


class SnowflakeConnector:
    def __init__(self, config: SnowflakeConfig) -> None:
        self._config = config
        self._conn: Any = None

    def connect(self) -> None:
        import snowflake.connector  # lazy import — optional dependency

        credentials: dict[str, str | None] = (
            {
                "private_key_file": self._config.private_key_file,
                "private_key_file_pwd": self._config.private_key_passphrase or None,
            }
            if self._config.private_key_file
            else {"password": self._config.password}
        )
        self._conn = snowflake.connector.connect(
            account=self._config.account,
            user=self._config.user,
            warehouse=self._config.warehouse,
            database=self._config.database,
            schema=self._config.schema,
            role=self._config.role,
            **credentials,
        )

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> "SnowflakeConnector":
        self.connect()
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def query(self, sql: str) -> pd.DataFrame:
        if not self._conn:
            self.connect()
        cursor = self._conn.cursor()
        try:
            cursor.execute(sql)
            try:
                return cursor.fetch_pandas_all()
            except Exception as exc:
                # Connector 4.x does not return SHOW and DESCRIBE results as pandas.
                # The name is compared because the package is optional.
                if type(exc).__name__ != "NotSupportedError":
                    raise
                columns = [column[0] for column in cursor.description]
                return pd.DataFrame(cursor.fetchall(), columns=columns)
        finally:
            cursor.close()

    def list_tables(self) -> list[dict[str, str]]:
        df = self.query(
            f"SHOW TABLES IN SCHEMA {self._config.database}.{self._config.schema}"
        )
        if df.empty:
            return []
        name_col = "name" if "name" in df.columns else df.columns[1]
        return [
            {
                "table": str(row[name_col]),
                "database": self._config.database,
                "schema": self._config.schema,
            }
            for _, row in df.iterrows()
        ]

    def health_check(self) -> dict[str, Any]:
        try:
            if not self._conn:
                self.connect()
            cursor = self._conn.cursor()
            cursor.execute("SELECT CURRENT_VERSION()")
            version = cursor.fetchone()[0]
            cursor.close()
            return {
                "status": "connected",
                "snowflake_version": version,
                "account": self._config.account,
                "database": self._config.database,
                "schema": self._config.schema,
            }
        except Exception:
            # The API returns this result, so the cause goes to the log only.
            LOGGER.exception("Snowflake health check failed.")
            return {"status": "error", "detail": "Snowflake is unavailable."}


def get_snowflake_connector() -> SnowflakeConnector:
    config = SnowflakeConfig.from_env()
    return SnowflakeConnector(config)
