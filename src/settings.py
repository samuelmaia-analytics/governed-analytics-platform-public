from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv


def env_flag(name: str, default: bool = False) -> bool:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    return raw_value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class LoggingSettings:
    format: str = "text"


@dataclass(frozen=True)
class OpenAISettings:
    enabled: bool
    api_key: str | None = field(repr=False)

    def validate_credentials(self) -> None:
        if not self.enabled:
            raise RuntimeError(
                "Integrações OpenAI estão desabilitadas. Defina OPENAI_ENABLED=true para habilitar."
            )
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY não configurada.")


@dataclass(frozen=True)
class AppSettings:
    logging: LoggingSettings
    openai: OpenAISettings


def load_app_settings() -> AppSettings:
    load_dotenv()
    return AppSettings(
        logging=LoggingSettings(format=os.getenv("LOG_FORMAT", "text").strip().lower()),
        openai=OpenAISettings(
            enabled=env_flag("OPENAI_ENABLED", default=False),
            api_key=os.getenv("OPENAI_API_KEY") or None,
        ),
    )


SETTINGS = load_app_settings()
