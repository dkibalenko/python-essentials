"""
Settings from the environment, with an optional `shop.toml` in the
current working directory as a fallback. Env vars always win.

Global state everywhere (os.environ, cwd) — the natural habitat of monkeypatch.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.errors import ConfigError

CONFIG_FILENAME     = "shop.toml"
DEFAULT_API_URL     = "https://payments.example.com"
DEFAULT_TIMEOUT     = 5.0
TRUTHY              = frozenset({"1", "true", "yes", "on"})


@dataclass(frozen=True)
class Settings:
    payment_api_url: str
    payment_api_key: str
    timeout_seconds: float = DEFAULT_TIMEOUT
    debug:           bool  = False


def _read_config_file(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open("rb") as handle:
        return tomllib.load(handle)


def load_settings() -> Settings:
    """
    Build Settings. Lookup order per key: env var → shop.toml → default.

    Keys: PAYMENT_API_URL, PAYMENT_API_KEY (required), PAYMENT_TIMEOUT, DEBUG.

    Raises:
        ConfigError: PAYMENT_API_KEY missing/empty, or PAYMENT_TIMEOUT not a
                     positive number.
    """
    file_values = _read_config_file(Path.cwd() / CONFIG_FILENAME)

    def lookup(key: str, default: str | None = None) -> str | None:
        if key in os.environ:
            return os.environ[key]
        if key in file_values:
            return str(file_values[key])
        return default

    api_key = lookup("PAYMENT_API_KEY")
    if not api_key:
        raise ConfigError("PAYMENT_API_KEY is required")

    raw_timeout = lookup("PAYMENT_TIMEOUT", str(DEFAULT_TIMEOUT))
    try:
        timeout = float(raw_timeout)  # type: ignore[arg-type]
    except ValueError:
        raise ConfigError(f"PAYMENT_TIMEOUT must be a number, got {raw_timeout!r}") from None
    if timeout <= 0:
        raise ConfigError(f"PAYMENT_TIMEOUT must be positive, got {timeout}")

    return Settings(
        payment_api_url=lookup("PAYMENT_API_URL", DEFAULT_API_URL),  # type: ignore[arg-type]
        payment_api_key=api_key,
        timeout_seconds=timeout,
        debug=(lookup("DEBUG", "false") or "").strip().lower() in TRUTHY,
    )
