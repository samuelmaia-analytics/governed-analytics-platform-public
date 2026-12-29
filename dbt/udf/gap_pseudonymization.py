"""dbt-duckdb plugin that exposes the project's keyed pseudonyms to SQL.

The key is read from the environment by the Python function, so it never appears
in compiled SQL, in dbt artifacts or in the DuckDB file.
"""

from __future__ import annotations

import sys
from pathlib import Path

from dbt.adapters.duckdb.plugins import BasePlugin
from duckdb import DuckDBPyConnection

REPOSITORY_ROOT = str(Path(__file__).resolve().parents[2])
if REPOSITORY_ROOT not in sys.path:
    sys.path.append(REPOSITORY_ROOT)

from src.pseudonymization import keyed_pseudonym  # noqa: E402


class Plugin(BasePlugin):
    def configure_connection(self, conn: DuckDBPyConnection) -> None:
        conn.create_function(
            "gap_pseudonymize", keyed_pseudonym, ["VARCHAR", "VARCHAR"], "VARCHAR"
        )
