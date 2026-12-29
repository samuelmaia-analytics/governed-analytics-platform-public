"""Fail-closed security checks with metadata-only console output."""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import zipfile
from datetime import date
from pathlib import Path
from typing import TypedDict

IMAGE = "ghcr.io/gitleaks/gitleaks:v8.30.1"


class AcceptedVulnerability(TypedDict):
    package: str
    version: str
    id: str
    review_by: date
    reason: str


# Temporary, reviewed exceptions. Each one covers a single package version and
# advisory, and stops applying after review_by or once a fixed version exists.
ACCEPTED_VULNERABILITIES: tuple[AcceptedVulnerability, ...] = (
    {
        "package": "pillow",
        "version": "13.0.0",
        "id": "CVE-2026-137940",
        "review_by": date(2027, 1, 27),
        "reason": "No fixed release on 2026-12-28; the project does not call PIL.ImageMath.",
    },
)


def is_accepted(dependency: dict, vulnerability: object, today: date) -> bool:
    # A missing fix_versions field is unknown, not "no fix available".
    if not isinstance(vulnerability, dict) or vulnerability.get("fix_versions") != []:
        return False
    identifiers = {vulnerability.get("id"), *(vulnerability.get("aliases") or [])}
    return any(
        dependency.get("name") == entry["package"]
        and dependency.get("version") == entry["version"]
        and entry["id"] in identifiers
        and today <= entry["review_by"]
        for entry in ACCEPTED_VULNERABILITIES
    )


def classify(stage: str, code: int, report: object, today: date | None = None) -> str:
    if stage == "dependencies":
        if not isinstance(report, dict) or not isinstance(
            report.get("dependencies"), list
        ):
            return "operational_error"
        deps = report["dependencies"]
        if any(not isinstance(d, dict) for d in deps):
            return "operational_error"
        findings = [(d, v) for d in deps for v in d.get("vulns") or []]
        current = today or date.today()
        if code in (0, 1) and any(not is_accepted(d, v, current) for d, v in findings):
            return "vulnerabilities"
        if any(d.get("skip_reason") for d in deps):
            return "incomplete_audit"
        if code == 1 and findings:
            return "pass_with_exceptions"
        return "pass" if code == 0 else "operational_error"
    if not isinstance(report, list):
        return "operational_error"
    if code == 10 and report:
        return "secret_findings"
    return "pass" if code == 0 and not report else "operational_error"


def execute(command: list[str]) -> int:
    # Never forward scanner output, including exception text, to Actions logs.
    return subprocess.run(
        command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ).returncode


def check(stage: str) -> int:
    code = -1
    category = "operational_error"
    try:
        with tempfile.TemporaryDirectory(prefix="gap-security-") as folder:
            root = Path(folder)
            report = root / "findings.json"
            if stage == "dependencies":
                requirements = root / "requirements.txt"
                code = execute(
                    [
                        "uv",
                        "export",
                        "--locked",
                        "--all-extras",
                        "--no-emit-project",
                        "--format",
                        "requirements-txt",
                        "--output-file",
                        str(requirements),
                    ]
                )
                if code != 0:
                    raise RuntimeError
                code = execute(
                    [
                        "uv",
                        "run",
                        "--no-sync",
                        "pip-audit",
                        "--progress-spinner",
                        "off",
                        "--requirement",
                        str(requirements),
                        "--no-deps",
                        "--disable-pip",
                        "--format",
                        "json",
                        "--output",
                        str(report),
                    ]
                )
            else:
                archive = root / "source.zip"
                code = execute(
                    ["git", "archive", "--format=zip", "--output", str(archive), "HEAD"]
                )
                if code != 0:
                    raise RuntimeError
                source = root / "source"
                source.mkdir()
                with zipfile.ZipFile(archive) as contents:
                    contents.extractall(source)
                code = execute(["docker", "pull", IMAGE])
                if code != 0:
                    raise RuntimeError
                output = root / "output"
                output.mkdir()
                report = output / "findings.json"
                code = execute(
                    [
                        "docker",
                        "run",
                        "--rm",
                        "--network",
                        "none",
                        "-v",
                        f"{source}:/scan:ro",
                        "-v",
                        f"{output}:/report:rw",
                        IMAGE,
                        "dir",
                        "/scan",
                        "--redact=100",
                        "--no-banner",
                        "--exit-code",
                        "10",
                        "--report-format",
                        "json",
                        "--report-path",
                        "/report/findings.json",
                    ]
                )
            category = classify(
                stage, code, json.loads(report.read_text(encoding="utf-8"))
            )
    except Exception:
        category = "operational_error"
    print(f"stage={stage} category={category} exit_code={code}")
    return 0 if category in {"pass", "pass_with_exceptions"} else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["dependencies", "secrets"])
    raise SystemExit(check(parser.parse_args().stage))
