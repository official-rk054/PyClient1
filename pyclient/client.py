"""Public ProductClient entry point."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from pyclient.config import ClientConfig, load_config
from pyclient.resources import (
    AuthResource,
    CategoriesResource,
    OrdersResource,
    ProductsResource,
    SpecificationsResource,
)
from pyclient.transport import HttpTransport


class ProductClient:
    """Synchronous HTTPX-based SDK client for the Product Management System.

    Supports context-manager usage (`with ProductClient(...) as client:`) and
    explicit `close()`. Access tokens are held in memory only.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        *,
        timeout: Optional[float] = None,
        env_file: Optional[str | Path] = None,
    ) -> None:
        self._config: ClientConfig = load_config(
            base_url=base_url,
            timeout=timeout,
            env_file=env_file,
        )
        self._transport = HttpTransport(self._config)
        self.auth = AuthResource(self._transport)
        self.categories = CategoriesResource(self._transport)
        self.products = ProductsResource(self._transport)
        self.specifications = SpecificationsResource(self._transport)
        self.orders = OrdersResource(self._transport)

    @property
    def base_url(self) -> str:
        """Return the normalized API base URL including `/api/v1`."""
        return self._transport.api_base_url

    @property
    def is_authenticated(self) -> bool:
        """Return True if an access token is currently stored in memory."""
        return self._transport.is_authenticated

    def set_token(self, token: str) -> None:
        """Store an access token in memory."""
        self._transport.set_token(token)

    def health(self) -> dict[str, str]:
        """Check backend liveness via `GET /health` (public)."""
        return dict(self._transport.request("GET", "/health", auth_required=False))

    def health_ready(self) -> dict[str, str]:
        """Check backend readiness via `GET /health/ready` (public)."""
        return dict(self._transport.request("GET", "/health/ready", auth_required=False))

    def logout(self) -> None:
        """Clear the in-memory access token."""
        self._transport.clear_token()

    def close(self) -> None:
        """Close underlying HTTPX connections."""
        self._transport.close()

    def __enter__(self) -> ProductClient:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()

    def __repr__(self) -> str:
        return (
            f"ProductClient(base_url={self.base_url!r}, "
            f"authenticated={self.is_authenticated})"
        )
