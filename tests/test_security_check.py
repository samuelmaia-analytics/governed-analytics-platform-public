"""Synthetic reports verify fail-closed security metadata without findings output."""
import importlib.util
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("security_check", Path(__file__).parents[1] / "scripts/security_check.py")
security = importlib.util.module_from_spec(spec)
spec.loader.exec_module(security)


@pytest.mark.parametrize("stage,code,report,expected", [
    ("dependencies", 0, {"dependencies": [{"vulns": []}]}, "pass"),
    ("dependencies", 1, {"dependencies": [{"vulns": [{"id": "SYNTHETIC"}]}]}, "vulnerabilities"),
    ("dependencies", 2, {"dependencies": []}, "operational_error"),
    ("dependencies", 1, {"dependencies": []}, "operational_error"),
    ("dependencies", 0, {"dependencies": [{"skip_reason": "SYNTHETIC"}]}, "incomplete_audit"),
    ("dependencies", 0, {}, "operational_error"),
    ("secrets", 0, [], "pass"),
    ("secrets", 10, [{"Secret": "PRIVATE_MARKER"}], "secret_findings"),
    ("secrets", 2, [], "operational_error"),
    ("secrets", 0, [{"Secret": "PRIVATE_MARKER"}], "operational_error"),
    ("secrets", 10, [], "operational_error"),
    ("secrets", 0, {}, "operational_error"),
])
def test_classification(stage, code, report, expected):
    assert security.classify(stage, code, report) == expected


@pytest.mark.parametrize("code,report,expected", [
    (0, {"dependencies": [{"vulns": []}]}, 0),
    (1, {"dependencies": [{"vulns": [{"id": "PRIVATE_MARKER"}]}]}, 1),
    (2, None, 1),
])
def test_dependency_runner_suppresses_findings(monkeypatch, capsys, code, report, expected):
    def execute(args):
        if args[:2] == ["uv", "export"]:
            assert "--locked" in args and "--no-emit-project" in args
            return 0
        assert args[:3] == ["uv", "run", "--no-sync"]
        assert "--no-deps" in args and "--disable-pip" in args
        if report is not None:
            Path(args[-1]).write_text(json.dumps(report))
        return code
    monkeypatch.setattr(security, "execute", execute)
    assert security.check("dependencies") == expected
    output = capsys.readouterr()
    assert "PRIVATE_MARKER" not in output.out + output.err
    assert f"exit_code={code}" in output.out


def test_missing_executable_is_blocking_and_redacted(monkeypatch, capsys):
    def execute(_args):
        raise OSError("PRIVATE_MARKER")
    monkeypatch.setattr(security, "execute", execute)
    assert security.check("dependencies") == 1
    assert "PRIVATE_MARKER" not in capsys.readouterr().out


@pytest.mark.parametrize("code,report,expected", [(0, [], 0), (10, [{"Secret": "PRIVATE_MARKER"}], 1), (2, None, 1)])
def test_secret_runner_is_offline_and_tree_only(monkeypatch, capsys, code, report, expected):
    def execute(args):
        if args[0] == "git":
            import zipfile
            with zipfile.ZipFile(args[4], "w") as archive:
                archive.writestr("synthetic.txt", "synthetic")
            return 0
        if args[1] == "pull":
            return 0
        assert "none" == args[args.index("--network") + 1]
        assert "--redact=100" in args and "--exit-code" in args
        output = next(a for a in args if a.endswith(":/report:rw")).removesuffix(":/report:rw")
        if report is not None:
            (Path(output) / "findings.json").write_text(json.dumps(report))
        return code
    monkeypatch.setattr(security, "execute", execute)
    assert security.check("secrets") == expected
    assert "PRIVATE_MARKER" not in capsys.readouterr().out


def test_export_failure_is_blocking_without_running_audit(monkeypatch, capsys):
    calls = []
    def execute(args):
        calls.append(args)
        return 2
    monkeypatch.setattr(security, "execute", execute)
    assert security.check("dependencies") == 1
    assert len(calls) == 1 and calls[0][:2] == ["uv", "export"]
    assert "category=operational_error exit_code=2" in capsys.readouterr().out


REVIEW_BY = date(2027, 1, 27)
# Past exception, kept as the sample entry that exercises the mechanism.
PILLOW = {
    "package": "pillow",
    "version": "13.0.0",
    "id": "CVE-2026-137940",
    "review_by": REVIEW_BY,
    "reason": "Sample entry",
}


@pytest.fixture
def pillow_exception(monkeypatch):
    monkeypatch.setattr(security, "ACCEPTED_VULNERABILITIES", (PILLOW,))


def _pillow(**changes):
    vuln = {"id": "CVE-2026-137940", "aliases": ["GHSA-rr9w-vmjp-9cg9"], "fix_versions": []}
    dependency = {"name": "pillow", "version": "13.0.0", "vulns": [vuln]}
    for key, value in changes.items():
        (dependency if key in dependency else vuln)[key] = value
    return dependency


def test_no_vulnerability_is_currently_accepted():
    assert security.ACCEPTED_VULNERABILITIES == ()


def test_finding_without_a_registered_exception_is_blocking():
    report = {"dependencies": [_pillow()]}
    assert security.classify("dependencies", 1, report, today=REVIEW_BY) == "vulnerabilities"


@pytest.mark.parametrize("dependency", [
    _pillow(),
    _pillow(id="GHSA-rr9w-vmjp-9cg9", aliases=["CVE-2026-137940"]),
])
def test_accepted_vulnerability_passes_until_review_date(dependency, pillow_exception):
    report = {"dependencies": [dependency, {"name": "clean", "version": "1", "vulns": []}]}
    assert security.classify("dependencies", 1, report, today=REVIEW_BY) == "pass_with_exceptions"


@pytest.mark.parametrize("dependency", [
    _pillow(name="other"),
    _pillow(version="13.0.1"),
    _pillow(id="SYNTHETIC", aliases=[]),
    _pillow(fix_versions=["13.0.1"]),
    _pillow(vulns=[_pillow()["vulns"][0], {"id": "SYNTHETIC", "fix_versions": []}]),
])
def test_exception_does_not_cover_other_findings_or_available_fixes(dependency, pillow_exception):
    assert security.classify("dependencies", 1, {"dependencies": [dependency]}, today=REVIEW_BY) == "vulnerabilities"


def test_exception_does_not_hide_a_finding_in_another_package(pillow_exception):
    report = {"dependencies": [_pillow(), {"name": "other", "version": "1", "vulns": [{"id": "SYNTHETIC"}]}]}
    assert security.classify("dependencies", 1, report, today=REVIEW_BY) == "vulnerabilities"


def test_exception_without_fix_information_is_blocking(pillow_exception):
    dependency = _pillow()
    del dependency["vulns"][0]["fix_versions"]
    assert security.classify("dependencies", 1, {"dependencies": [dependency]}, today=REVIEW_BY) == "vulnerabilities"


def test_exception_expires_after_review_date(pillow_exception):
    report = {"dependencies": [_pillow()]}
    assert security.classify("dependencies", 1, report, today=REVIEW_BY + timedelta(days=1)) == "vulnerabilities"


def test_exception_does_not_hide_incomplete_audit(pillow_exception):
    report = {"dependencies": [_pillow(), {"name": "other", "skip_reason": "SYNTHETIC"}]}
    assert security.classify("dependencies", 1, report, today=REVIEW_BY) == "incomplete_audit"


@pytest.mark.parametrize("review_by,expected,category", [
    (date.max, 0, "pass_with_exceptions"),
    (date.min, 1, "vulnerabilities"),
])
def test_dependency_runner_applies_exception(monkeypatch, capsys, review_by, expected, category):
    def execute(args):
        if args[:2] == ["uv", "export"]:
            return 0
        Path(args[-1]).write_text(json.dumps({"dependencies": [_pillow()]}))
        return 1
    monkeypatch.setattr(security, "execute", execute)
    monkeypatch.setattr(security, "ACCEPTED_VULNERABILITIES", ({**PILLOW, "review_by": review_by},))
    assert security.check("dependencies") == expected
    assert f"category={category} exit_code=1" in capsys.readouterr().out
