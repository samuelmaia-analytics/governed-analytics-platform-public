"""Prepare the files for the Microsoft Fabric notebook. See fabric/README.md.

Nothing is sent: the files are written to a folder, for a manual upload.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from snowflake_olist import read_sources  # noqa: E402
from snowflake_trial import (  # noqa: E402
    ROOT,
    SQL_DIR,
    authorized_totals,
    outside_repository,
)

from src.olist_totals import TOTALS_PATH  # noqa: E402

SQL_FILE = "olist_transform.sql"


def spark_sql(sql: str) -> str:
    """The same rules in Spark SQL: one Lakehouse schema, and text without a length."""
    sql = re.sub(r"\bolist_(raw|core)\.", r"\1_", sql).replace("olist_mart.", "")
    return sql.replace("AS VARCHAR)", "AS STRING)")


def prepare(source: Path, folder: Path) -> list[str]:
    folder = outside_repository(folder)
    authorized_totals()
    frames = read_sources(source)
    folder.mkdir(parents=True, exist_ok=True)
    for table, frame in frames.items():
        frame.to_csv(folder / f"{table}.csv", index=False)
    sql = (SQL_DIR / SQL_FILE).read_text(encoding="utf-8")
    (folder / SQL_FILE).write_text(spark_sql(sql), encoding="utf-8")
    shutil.copyfile(ROOT / TOTALS_PATH, folder / Path(TOTALS_PATH).name)
    return [*(f"{table}.csv" for table in frames), SQL_FILE, Path(TOTALS_PATH).name]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--folder", type=Path, required=True)
    args = parser.parse_args()
    print(f"Created in {args.folder}: {', '.join(prepare(args.source, args.folder))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
