"""Keyed pseudonyms shared by the published layer, the Power BI export and dbt."""

from __future__ import annotations

import hashlib
import hmac
import os
from collections.abc import Mapping
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
KEY_VARIABLE = "GAP_PSEUDONYMIZATION_KEY"
MINIMUM_KEY_LENGTH = 32


def load_pseudonymization_key(environ: Mapping[str, str] | None = None) -> bytes:
    """Return the secret key, or refuse to continue when it is missing or short."""
    if environ is None:
        if KEY_VARIABLE not in os.environ:
            load_dotenv(PROJECT_ROOT / ".env")
        environ = os.environ
    key = environ.get(KEY_VARIABLE, "").strip()
    if len(key) < MINIMUM_KEY_LENGTH:
        raise RuntimeError(
            f"{KEY_VARIABLE} ausente ou com menos de {MINIMUM_KEY_LENGTH} "
            "caracteres. Nenhum identificador foi pseudonimizado. Consulte "
            "README.md."
        )
    return key.encode("utf-8")


def keyed_pseudonym(value: str, prefix: str) -> str:
    message = f"{prefix}:{value}".encode("utf-8")
    digest = hmac.digest(load_pseudonymization_key(), message, hashlib.sha256)
    return f"{prefix}_{digest.hex()[:16]}"
