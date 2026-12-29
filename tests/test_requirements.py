from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = "olist-governed-analytics-platform"


def test_pyproject_declares_dev_tooling() -> None:
    pyproject_path = Path(__file__).resolve().parent.parent / "pyproject.toml"
    content = pyproject_path.read_text(encoding="utf-8")

    assert "dev = [" in content
    assert '"ruff>=0.12,<0.16"' in content


def test_uv_lock_exists_with_pinned_core_dependencies() -> None:
    uv_lock_path = Path(__file__).resolve().parent.parent / "uv.lock"

    uv_lock = {
        line.strip()
        for line in uv_lock_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }

    assert any('name = "pandas"' in line for line in uv_lock)
    assert any('name = "requests"' in line for line in uv_lock)


def _exported_requirements() -> dict[tuple[str, str], set[str]]:
    content = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    exported: dict[tuple[str, str], set[str]] = {}
    for entry in re.split(r"\n(?=[a-z0-9])", content):
        pin = re.match(r"([a-z0-9._-]+)(?:\[[^\]]+\])?==([^\s;]+)", entry)
        if pin:
            exported[pin.group(1), pin.group(2)] = set(
                re.findall(r"--hash=(sha256:[0-9a-f]{64})", entry)
            )
    return exported


def _locked_requirements() -> dict[tuple[str, str], set[str]]:
    """Follow the lock from the project, with the extra used by the export."""
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    packages: dict[str, list[dict]] = {}
    for package in lock["package"]:
        packages.setdefault(package["name"], []).append(package)

    locked: dict[tuple[str, str], set[str]] = {}
    pending = [(PROJECT, None), (PROJECT, "snowflake")]
    visited = set()
    while pending:
        name, extra = pending.pop()
        if (name, extra) in visited:
            continue
        visited.add((name, extra))
        for package in packages[name]:
            if name != PROJECT:
                files = [*package.get("wheels", []), package.get("sdist", {})]
                locked[name, package["version"]] = {
                    file["hash"] for file in files if "hash" in file
                }
            dependencies = (
                package.get("optional-dependencies", {}).get(extra, [])
                if extra
                else package.get("dependencies", [])
            )
            for dependency in dependencies:
                pending.append((dependency["name"], None))
                pending += [(dependency["name"], e) for e in dependency.get("extra", [])]
    return locked


def test_requirements_match_the_lock_file() -> None:
    """The public dashboard installs requirements.txt; CI tests uv.lock."""
    exported = _exported_requirements()

    assert exported
    assert exported == _locked_requirements(), (
        "requirements.txt difere do uv.lock. Gere-o novamente com o comando do "
        "cabeçalho do arquivo."
    )
