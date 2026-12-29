from __future__ import annotations

import hashlib

import pandas as pd
import pytest

from src.privacy_transformations import (
    apply_privacy_actions,
    generalize_date_to_year,
    mask_cnpj,
    mask_cpf,
    mask_email,
    mask_phone,
)


def test_masking_helpers() -> None:
    assert mask_email("alice@example.com").startswith("a***@")
    assert mask_cpf("123.456.789-09").endswith("-09")
    assert mask_cnpj("12.345.678/0001-99").endswith("-99")
    assert mask_phone("+55 11 99999-0000").endswith("0000")
    assert generalize_date_to_year("2024-05-01") == "2024"


def test_apply_privacy_actions() -> None:
    df = pd.DataFrame(
        {
            "email": ["alice@example.com"],
            "cpf": ["123.456.789-09"],
            "order_date": ["2025-01-10"],
            "notes": ["internal"],
        }
    )
    classification_df = pd.DataFrame(
        {
            "column_name": ["email", "cpf", "order_date", "notes"],
            "recommended_action": ["mask", "remove", "anonymize", "review"],
        }
    )
    transformed, metadata = apply_privacy_actions(df, classification_df)
    assert "cpf" not in transformed.columns
    assert transformed.loc[0, "email"].startswith("a***@")
    assert transformed.loc[0, "order_date"] == "2025"
    assert "review" in metadata["action"].tolist()


@pytest.mark.parametrize(
    ("column", "action"),
    [("health_status", "anonymize"), ("customer_name", "mask")],
)
def test_protected_values_cannot_be_recovered_or_compared(
    column: str, action: str
) -> None:
    originals = ["asma", "diabetes", "diabetes", "", None, 42]
    df = pd.DataFrame({column: pd.Series(originals, dtype="object")})
    classification_df = pd.DataFrame(
        {"column_name": [column], "recommended_action": [action]}
    )

    transformed, _ = apply_privacy_actions(df, classification_df)

    # A guessed value must not match, and repeated or empty values must not show.
    guesses = {str(value or "") for value in originals}
    guesses |= {hashlib.sha256(guess.encode()).hexdigest() for guess in guesses}
    assert not guesses & set(transformed[column])
    assert transformed[column].tolist() == ["[protegido]"] * len(originals)
    assert df[column].tolist() == originals


def test_protected_output_is_identical_between_runs() -> None:
    """Downloads are authorized by the exact hash of the generated file."""
    df = pd.DataFrame({"health_status": ["asma", None]})
    classification_df = pd.DataFrame(
        {"column_name": ["health_status"], "recommended_action": ["anonymize"]}
    )

    first, _ = apply_privacy_actions(df, classification_df)
    second, _ = apply_privacy_actions(df, classification_df)

    assert first.to_csv(index=False) == second.to_csv(index=False)
