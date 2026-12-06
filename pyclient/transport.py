"""HTTPX transport layer with HTTP Basic Auth and safe error handling."""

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
_AUTH_SCHEME_PATTERN = re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9\-._~+/]+=*")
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
    scrubbed = _AUTH_SCHEME_PATTERN.sub(r"\1 [REDACTED]", text)
    return scrubbed[:500]


class HttpTransport:
    """Manages HTTPX client lifecycle, HTTP Basic Auth, and error mapping."""

    def __init__(self, config: ClientConfig) -> None:
        self._config = config
        self._api_base_url = _normalize_api_base_url(config.base_url)
        self._basic_auth: Optional[httpx.BasicAuth] = None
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
        """Return True if Basic Auth credentials are currently configured."""
        return self._basic_auth is not None

    def set_basic_auth(self, username: str, password: str) -> None:
        """Configure HTTP Basic Authentication credentials in memory."""
        if not isinstance(username, str) or not isinstance(password, str):
            raise ValueError("Username and password must be strings.")
        if any(ch in username for ch in ("\r", "\n", "\x00", ":")):
            raise ValueError("Username must not contain ':' or control characters.")
        if any(ch in password for ch in ("\r", "\n", "\x00")):
            raise ValueError("Password must not contain control characters.")
        if not username.strip() or not password:
            raise ValueError("Username and password must be non-empty.")
        self._basic_auth = httpx.BasicAuth(username=username, password=password)

    def clear_auth(self) -> None:
        """Clear configured Basic Auth credentials from memory."""
        self._basic_auth = None

    def close(self) -> None:
        """Clear in-memory credentials and close the underlying HTTPX client."""
        self._basic_auth = None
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
            auth_required: When True and credentials are configured, attach HTTP Basic Auth.
                When False (public routes), never attach Authorization headers.
            json: Optional JSON request body.
            data: Optional form-encoded request body.
            params: Optional query parameters.

        Returns:
            Parsed JSON response, or None for empty/204 responses.
        """
        if self._closed:
            raise TransportError("Client is closed.")

        request_auth = self._basic_auth if auth_required else None

        try:
            response = self._client.request(
                method=method.upper(),
                url=path,
                auth=request_auth,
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
