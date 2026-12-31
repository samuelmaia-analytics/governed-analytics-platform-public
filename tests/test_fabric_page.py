from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app.views import fabric_test as page

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "fabric/evidence/olist_evidence.json"


def test_page_matches_the_evidence_and_the_measures() -> None:
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    assert datetime.fromisoformat(evidence["recorded_at"]) == page.RECORDED_AT
    assert evidence["power_bi_checked"] is True
    # The notebook compares the result with this exact file only.
    notebook = (ROOT / "fabric/gap_olist.ipynb").read_text(encoding="utf-8")
    assert f'APPROVED_SHA256 = \\"{evidence["totals_sha256"]}\\"' in notebook
    assert [(item["check"], item["duration_ms"]) for item in evidence["checks"]] == [
        (item.name, item.duration_ms) for item in page.CHECKS
    ]
    assert all(item["passed"] is True for item in evidence["checks"])
    details = [item["detail"] for item in evidence["checks"]]
    assert details[0] == ", ".join(f"{table} {rows}" for table, rows in page.ROWS.items())
    assert details[2] == "112650 kept, 0 in Quarantine"
    assert [int(detail.split()[0]) for detail in details[3:5]] == list(page.GROUPS.values())
    assert details[5] == ", ".join(measure.split(" = ")[0] for measure in page.MEASURES)
    dax = (ROOT / "fabric/measures.dax").read_text(encoding="utf-8")
    assert re.findall(r"^[A-Z][\w ]*? = .*$", dax, re.M) == list(page.MEASURES)
    # The evidence must not identify the account, the user or the workspace.
    text = EVIDENCE.read_text(encoding="utf-8").lower()
    assert not any(word in text for word in ("@", "onmicrosoft", "workspace"))


@pytest.mark.parametrize(
    ("locale", "expected", "limit"),
    [
        ("pt-BR", ["311.532", "635 de 635", "3 de 3", "117,2 s"], "sem uso em produção"),
        ("en-US", ["311,532", "635 of 635", "3 of 3", "117.2 s"], "no production use"),
    ],
)
def test_page_shows_the_recorded_run(locale: str, expected: list[str], limit: str) -> None:
    def render(locale: str) -> None:
        from app.views.fabric_test import render_fabric_test

        render_fabric_test(locale == "en-US")

    app = AppTest.from_function(render, args=(locale,)).run()
    assert not app.exception
    assert [metric.value for metric in app.metric] == expected
    assert limit in app.info[0].value
    rendered = " ".join(item.value for item in (*app.markdown, *app.caption))
    assert "19:54" in rendered and "CC BY-NC-SA 4.0" in rendered
