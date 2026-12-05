"""HTTPX transport layer with in-memory token management and safe error handling."""

from __future__ import annotations

import re
from typing import Any, Mapping, Optional

import httpx

from pyclient.config import ClientConfig
from pyclient.exceptions import (
    NetworkError,
    TimeoutError as PyClientTimeoutError,
    TransportError,
    exception_for_status,
)

API_PREFIX = "/api/v1"
_BEARER_PATTERN = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*")
_SENSITIVE_KEYS = frozenset(
    {
        "password",
        "access_token",
        "refresh_token",
        "token",
        "authorization",
        "secret",
        "client_secret",
        "api_key",
        "x-api-key",
        "cookie",
        "set-cookie",
        "jwt",
        "bearer",
    }
)


def _normalize_api_base_url(base_url: str) -> str:
    stripped = base_url.rstrip("/")
    if stripped.endswith(API_PREFIX):
        return stripped
    return f"{stripped}{API_PREFIX}"


def _redact_sensitive(value: Any) -> Any:
    """Recursively redact sensitive keys from response details."""
    if isinstance(value, Mapping):
        return {
            k: ("[REDACTED]" if str(k).lower() in _SENSITIVE_KEYS else _redact_sensitive(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_redact_sensitive(item) for item in value]
    return value


def _extract_safe_detail(response: httpx.Response) -> Any:
    """Extract a redacted JSON or text detail from an error response."""
    media_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type == "application/json" or media_type.endswith("+json"):
        try:
            return _redact_sensitive(response.json())
        except ValueError:
            pass
    text = response.text.strip()
    if not text:
        return None
    scrubbed = _BEARER_PATTERN.sub("Bearer [REDACTED]", text)
    return scrubbed[:500]


class HttpTransport:
    """Manages HTTPX client lifecycle, bearer auth headers, and error mapping."""

    def __init__(self, config: ClientConfig) -> None:
        self._config = config
        self._api_base_url = _normalize_api_base_url(config.base_url)
        self._access_token: Optional[str] = None
        self._closed = False
        self._client = httpx.Client(
            base_url=self._api_base_url,
            timeout=httpx.Timeout(config.timeout),
            verify=True,
            follow_redirects=False,
            transport=httpx.HTTPTransport(retries=0),
            headers={"Accept": "application/json"},
        )

    @property
    def api_base_url(self) -> str:
        """Return the normalized API base URL including `/api/v1`."""
        return self._api_base_url

    @property
    def is_authenticated(self) -> bool:
        """Return True if an access token is currently held in memory."""
        return self._access_token is not None

    def set_token(self, token: str) -> None:
        """Store an access token in memory."""
        if any(ch in token for ch in ("\r", "\n", "\x00")):
            raise ValueError("Access token must not contain control characters.")
        cleaned = token.strip()
        if cleaned.lower() == "bearer":
            raise ValueError("Access token must be a non-empty string.")
        if cleaned.lower().startswith("bearer "):
            cleaned = cleaned[7:].strip()
        if not cleaned:
            raise ValueError("Access token must be a non-empty string.")
        self._access_token = cleaned

    def clear_token(self) -> None:
        """Clear the in-memory access token."""
        self._access_token = None

    def close(self) -> None:
        """Clear in-memory credentials and close the underlying HTTPX client."""
        self._access_token = None
        self._closed = True
        self._client.close()

    def request(
        self,
        method: str,
        path: str,
        *,
        auth_required: bool = True,
        json: Optional[Any] = None,
        data: Optional[Mapping[str, Any]] = None,
        params: Optional[Mapping[str, Any]] = None,
    ) -> Any:
        """Execute an HTTP request against the FastAPI backend.

        Args:
            method: HTTP method (GET, POST, PUT, DELETE).
            path: Route path relative to `/api/v1` (e.g. `/products`).
            auth_required: When True and a token is stored, attach Bearer auth.
                When False (public routes), never attach Authorization headers.
            json: Optional JSON request body.
            data: Optional form-encoded request body.
            params: Optional query parameters.

        Returns:
            Parsed JSON response, or None for empty/204 responses.
        """
        if self._closed:
            raise TransportError("Client is closed.")

        headers: dict[str, str] = {}
        if auth_required and self._access_token is not None:
            headers["Authorization"] = f"Bearer {self._access_token}"

        try:
            response = self._client.request(
                method=method.upper(),
                url=path,
                headers=headers,
                json=json,
                data=data,
                params=params,
            )
        except httpx.TimeoutException:
            raise PyClientTimeoutError(
                f"Request {method.upper()} {path} timed out after {self._config.timeout}s."
            ) from None
        except httpx.HTTPError as exc:
            raise NetworkError(
                f"Network error during {method.upper()} {path}: {type(exc).__name__}"
            ) from None

        if response.is_error or response.is_redirect:
            detail = _extract_safe_detail(response)
            exc_cls = exception_for_status(response.status_code)
            raise exc_cls(
                f"API error {response.status_code} for {method.upper()} {path}",
                status_code=response.status_code,
                detail=detail,
            )

        if response.status_code == 204 or not response.content:
            return None

        try:
            return response.json()
        except ValueError:
            return response.text

    def __repr__(self) -> str:
        return (
            f"HttpTransport(api_base_url={self._api_base_url!r}, "
            f"authenticated={self.is_authenticated})"
        )
