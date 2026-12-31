"""The approved Olist totals: grant, publication check and pages."""

from __future__ import annotations

import hashlib
import json

import pytest

from src import olist_totals, repository_publication
from tests.synthetic_olist_totals import synthetic_items

REVOCATIONS = {"version": 1, "revoked_sha256": [], "revoked_artifacts": []}


@pytest.fixture(autouse=True)
def default_revocations(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GAP_PUBLIC_REVOCATIONS_PATH", raising=False)


@pytest.fixture(scope="module")
def totals() -> dict:
    return olist_totals.build_totals(synthetic_items())


def _registry(digest: str, **change: object) -> dict:
    return {"version": 1, "authorizations": [{
        "file": olist_totals.TOTALS_PATH, "sha256": digest,
        "purpose": olist_totals.TOTALS_PURPOSE, "audience": "public",
        "status": "Approved", "publication_authorized": True, **change,
    }]}


def test_the_real_file_is_approved_and_has_no_small_group() -> None:
    real = olist_totals.load_totals()
    assert real is not None
    gmv = real["totals"]["gmv"]
    for section in ("monthly", "customer_states", "categories", "seller_tiers",
                    "seller_states", "seller_deciles"):
        assert sum(row["gmv"] for row in real[section]) == pytest.approx(gmv, abs=1), section
    for section, size in (("monthly", "orders"), ("customer_states", "orders"),
                          ("categories", "orders"), ("seller_tiers", "sellers"),
                          ("seller_states", "sellers"), ("seller_deciles", "sellers"),
                          ("repurchase", "customers"), ("ratings", "orders")):
        assert min(row[size] for row in real[section]) >= olist_totals.MIN_GROUP


@pytest.mark.parametrize(
    "change",
    [{"sha256": "0" * 64}, {"status": "Pending"}, {"publication_authorized": "true"},
     {"audience": "internal"}, {"purpose": "synthetic_demo_preview"},
     {"file": "data/public/other.json"}],
)
def test_publication_check_needs_the_exact_grant(change: dict) -> None:
    name, content = olist_totals.TOTALS_PATH, b"{}"
    digest = hashlib.sha256(content).hexdigest()

    def problems(registry: dict, path: str = name, **revoked: list[str]) -> list[str]:
        files = {
            path: content,
            repository_publication.PUBLIC_POLICY: json.dumps(
                {"version": 1, "denied_fingerprints": ["0" * 64]}
            ).encode(),
            repository_publication.PUBLIC_REVOCATIONS: json.dumps(
                {**REVOCATIONS, **revoked}
            ).encode(),
            repository_publication.PUBLIC_AUTHORIZATIONS: json.dumps(registry).encode(),
        }
        return repository_publication.snapshot_problems(files, dict.fromkeys(files, "100644"))

    assert problems(_registry(digest)) == []
    assert problems(_registry(digest), "data/public/other.json")
    assert problems(_registry(digest), revoked_sha256=[digest])
    assert problems(_registry(digest), revoked_artifacts=[name])
    assert problems(_registry(digest, **change)) == [
        f"Public distribution requires authorization: {name}"
    ]


def test_the_sample_does_not_accept_the_purpose_of_the_totals() -> None:
    name = "data/samples/gap_public_demo_synthetic_v1.parquet"
    grant = _registry("a" * 64, file=name)
    files = {repository_publication.PUBLIC_AUTHORIZATIONS: json.dumps(grant).encode()}
    assert not repository_publication._public_distribution_authorized(files, name, "a" * 64)


@pytest.mark.parametrize("locale", ["pt-BR", "en-US"])
@pytest.mark.parametrize("page", ["revenue", "sellers", "retention"])
def test_pages_render_with_source_and_license(
    monkeypatch: pytest.MonkeyPatch, totals: dict, locale: str, page: str
) -> None:
    from streamlit.testing.v1 import AppTest

    def render(page: str, totals: dict, locale: str) -> None:
        from app.views import olist_analytics

        getattr(olist_analytics, f"render_olist_{page}")(totals, locale)

    monkeypatch.setenv("GAP_PUBLIC_VISITOR_MODE", "true")
    app = AppTest.from_function(render, args=(page, totals, locale)).run()
    assert not app.exception
    assert any("CC BY-NC-SA 4.0" in item.value for item in app.caption)
    if page == "revenue":
        before = app.metric[1].value
        app.multiselect(key=f"olist_regions_{locale}").set_value(["Sul"]).run()
        assert not app.exception
        assert before == ("1,200" if locale == "en-US" else "1.200")
        assert app.metric[1].value == "240"


def test_git_keeps_the_exact_bytes_of_the_file() -> None:
    rules = (olist_totals.PROJECT_ROOT / ".gitattributes").read_text(encoding="utf-8")
    assert f"{olist_totals.TOTALS_PATH} -text" in rules.splitlines()


@pytest.mark.parametrize("available", [True, False])
def test_overview_always_says_that_it_uses_a_synthetic_sample(
    monkeypatch: pytest.MonkeyPatch, available: bool
) -> None:
    from app.views import executive_overview

    shown: list[str] = []
    monkeypatch.setattr(executive_overview, "load_totals", lambda: {} if available else None)
    monkeypatch.setattr(executive_overview.st, "markdown", lambda text, **_: shown.append(text))
    executive_overview.render_executive_hero("pt-BR", public_mode=True)
    assert "sintétic" in shown[0]
    assert ("Totais reais do Olist" in shown[0]) is available


@pytest.mark.parametrize("available", [True, False])
def test_analysis_pages_use_the_totals_only_when_approved(
    monkeypatch: pytest.MonkeyPatch, available: bool
) -> None:
    import app.main as main

    monkeypatch.setenv("GAP_PUBLIC_VISITOR_MODE", "true")
    calls: list[str] = []
    monkeypatch.setattr(main, "load_totals", lambda: {"version": 1} if available else None)
    for name in ("render_olist_revenue", "render_olist_sellers", "render_olist_retention",
                 "render_revenue_analytics", "render_seller_performance",
                 "render_cohort_retention"):
        monkeypatch.setattr(main, name, lambda *_a, name=name, **_k: calls.append(name))
    context = type("Context", (), {"df": None})()
    pages = (main._render_revenue_page, main._render_seller_performance_page,
             main._render_cohort_retention_page)
    for page in pages:
        page(context, "pt-BR")
    olist = ["render_olist_revenue", "render_olist_sellers", "render_olist_retention"]
    sample = ["render_revenue_analytics", "render_seller_performance", "render_cohort_retention"]
    assert calls == (olist if available else sample)
    calls.clear()
    monkeypatch.setenv("GAP_PUBLIC_VISITOR_MODE", "false")
    for page in pages:
        page(context, "pt-BR")
    assert calls == sample
