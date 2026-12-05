"""Exception hierarchy for PyClient."""

from __future__ import annotations

from typing import Any, Optional


class PyClientError(Exception):
    """Base exception for all PyClient errors."""


class TransportError(PyClientError):
    """Raised when an HTTP transport failure occurs before receiving a response."""


class TimeoutError(TransportError):
    """Raised when an HTTP request exceeds the configured finite timeout."""


class NetworkError(TransportError):
    """Raised on connection, DNS, TLS, or other network-level failures."""


class APIError(PyClientError):
    """Raised when the backend returns a non-2xx HTTP status code.

    Attributes:
        status_code: HTTP status code returned by the backend.
        detail: Safe, redacted error detail extracted from the response (if any).
    """

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        detail: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.detail = detail


class AuthenticationError(APIError):
    """Raised on HTTP 401 Unauthorized responses."""


class AuthorizationError(APIError):
    """Raised on HTTP 403 Forbidden responses."""


class NotFoundError(APIError):
    """Raised on HTTP 404 Not Found responses."""


class ConflictError(APIError):
    """Raised on HTTP 409 Conflict responses."""


class ValidationError(APIError):
    """Raised on HTTP 400 Bad Request or 422 Unprocessable Entity responses."""


class ServerError(APIError):
    """Raised on HTTP 5xx server error responses."""


_STATUS_EXCEPTION_MAP: dict[int, type[APIError]] = {
    400: ValidationError,
    401: AuthenticationError,
    403: AuthorizationError,
    404: NotFoundError,
    409: ConflictError,
    422: ValidationError,
}


def exception_for_status(status_code: int) -> type[APIError]:
    """Return the appropriate APIError subclass for an HTTP status code."""
    if status_code in _STATUS_EXCEPTION_MAP:
        return _STATUS_EXCEPTION_MAP[status_code]
    if 500 <= status_code < 600:
        return ServerError
    return APIError
