"""Shared base class and helpers for PyClient resource interfaces."""

from __future__ import annotations

from uuid import UUID

from pyclient.models import parse_uuid
from pyclient.transport import HttpTransport


def _format_resource_id(resource_id: UUID | str, name: str = "id") -> str:
    """Validate and convert a UUID or UUID string identifier to a safe path segment."""
    return str(parse_uuid(resource_id, name))


class BaseResource:
    """Base class for API resource interfaces."""

    def __init__(self, transport: HttpTransport) -> None:
        self._transport = transport
