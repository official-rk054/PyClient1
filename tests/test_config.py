"""Unit tests for configuration loading and validation."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from pyclient.config import DEFAULT_TIMEOUT_SECONDS, load_config


def test_explicit_config_overrides_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PYCLIENT_BASE_URL", "http://env.example.com/api/v1")
    monkeypatch.setenv("PYCLIENT_TIMEOUT", "25")

    cfg = load_config(base_url="https://explicit.example.com", timeout=5.0)
    assert cfg.base_url == "https://explicit.example.com"
    assert cfg.timeout == 5.0


def test_loads_from_dotenv_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PYCLIENT_BASE_URL", raising=False)
    monkeypatch.delenv("PYCLIENT_TIMEOUT", raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "PYCLIENT_BASE_URL=http://127.0.0.1:8000/api/v1\nPYCLIENT_TIMEOUT=15\n",
        encoding="utf-8",
    )

    cfg = load_config(env_file=env_file)
    assert cfg.base_url == "http://127.0.0.1:8000/api/v1"
    assert cfg.timeout == 15.0


def test_default_timeout_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PYCLIENT_BASE_URL", "http://127.0.0.1:8000/api/v1")
    monkeypatch.delenv("PYCLIENT_TIMEOUT", raising=False)

    cfg = load_config()
    assert cfg.timeout == DEFAULT_TIMEOUT_SECONDS


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "   ",
        "ftp://example.com",
        "localhost:8000",
        "http://",
        "https://user:secret@api.example.com",
        "https://api.example.com?token=abc",
        "https://api.example.com#frag",
    ],
)
def test_invalid_base_url_raises(bad_url: str) -> None:
    with pytest.raises(ValueError):
        load_config(base_url=bad_url, timeout=5.0)


@pytest.mark.parametrize("bad_timeout", [0.0, -1.0, math.inf, math.nan, True, False])
def test_invalid_timeout_raises(bad_timeout: float) -> None:
    with pytest.raises(ValueError):
        load_config(base_url="http://127.0.0.1:8000", timeout=bad_timeout)
