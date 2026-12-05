"""Configuration loading for PyClient."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from dotenv import load_dotenv

DEFAULT_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class ClientConfig:
    """Resolved client configuration.

    Attributes:
        base_url: Base URL of the FastAPI backend (including `/api/v1` or root URL).
        timeout: Finite request timeout in seconds.
    """

    base_url: str
    timeout: float = DEFAULT_TIMEOUT_SECONDS

    def __post_init__(self) -> None:
        normalized = self.base_url.strip().rstrip("/")
        if not normalized:
            raise ValueError("base_url must be a non-empty URL string.")

        parsed = urlparse(normalized)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("base_url must be a valid HTTP or HTTPS URL.")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("base_url must not contain embedded credentials.")
        if parsed.query or parsed.fragment:
            raise ValueError("base_url must not contain query parameters or fragments.")
        object.__setattr__(self, "base_url", normalized)

        if isinstance(self.timeout, bool) or not math.isfinite(self.timeout) or self.timeout <= 0:
            raise ValueError("timeout must be a finite positive number in seconds.")


def load_config(
    *,
    base_url: Optional[str] = None,
    timeout: Optional[float] = None,
    env_file: Optional[str | Path] = None,
) -> ClientConfig:
    """Load PyClient configuration from explicit arguments, environment, or `.env`.

    Explicit arguments take precedence over environment variables.
    """
    if env_file is not None:
        load_dotenv(dotenv_path=env_file, override=False)
    else:
        load_dotenv(override=False)

    resolved_base_url = base_url if base_url is not None else os.getenv("PYCLIENT_BASE_URL", "")
    if timeout is not None:
        if isinstance(timeout, bool):
            raise ValueError("timeout must be a finite positive number in seconds.")
        resolved_timeout = float(timeout)
    else:
        raw_timeout = os.getenv("PYCLIENT_TIMEOUT")
        if raw_timeout is not None and raw_timeout.strip() != "":
            try:
                resolved_timeout = float(raw_timeout)
            except ValueError as exc:
                raise ValueError("PYCLIENT_TIMEOUT must be a valid number.") from exc
        else:
            resolved_timeout = DEFAULT_TIMEOUT_SECONDS

    return ClientConfig(base_url=resolved_base_url, timeout=resolved_timeout)
