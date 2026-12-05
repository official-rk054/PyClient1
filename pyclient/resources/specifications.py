"""Specifications resource interface (`/products/{product_id}/specifications`, `/specifications/{specification_id}`)."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from pyclient.models import (
    MessageResponse,
    SpecificationResponse,
    _require_list,
    validate_pagination,
)
from pyclient.resources.base import BaseResource, _format_resource_id


class SpecificationsResource(BaseResource):
    """Client interface for product specification endpoints."""

    def list_for_product(
        self,
        product_id: UUID | str,
        *,
        skip: int = 0,
        limit: int = 100,
    ) -> list[SpecificationResponse]:
        """List specifications for a product via `GET /products/{product_id}/specifications`."""
        pid = _format_resource_id(product_id, "product_id")
        params = validate_pagination(skip, limit)
        data = self._transport.request(
            "GET",
            f"/products/{pid}/specifications",
            auth_required=True,
            params=params,
        )
        return [
            SpecificationResponse.from_dict(item)
            for item in _require_list(data, "SpecificationResponse list")
        ]

    def create_for_product(
        self,
        product_id: UUID | str,
        *,
        key: str,
        value: str,
    ) -> SpecificationResponse:
        """Create a specification for a product via `POST /products/{product_id}/specifications` (admin)."""
        pid = _format_resource_id(product_id, "product_id")
        if not (1 <= len(key) <= 100):
            raise ValueError("key must be between 1 and 100 characters.")
        if not (1 <= len(value) <= 500):
            raise ValueError("value must be between 1 and 500 characters.")

        data = self._transport.request(
            "POST",
            f"/products/{pid}/specifications",
            auth_required=True,
            json={"key": key, "value": value},
        )
        return SpecificationResponse.from_dict(data)

    def update(
        self,
        specification_id: UUID | str,
        *,
        key: Optional[str] = None,
        value: Optional[str] = None,
    ) -> SpecificationResponse:
        """Update a specification via `PUT /specifications/{specification_id}` (admin)."""
        sid = _format_resource_id(specification_id, "specification_id")
        payload: dict[str, object] = {}
        if key is not None:
            if not (1 <= len(key) <= 100):
                raise ValueError("key must be between 1 and 100 characters.")
            payload["key"] = key
        if value is not None:
            if not (1 <= len(value) <= 500):
                raise ValueError("value must be between 1 and 500 characters.")
            payload["value"] = value

        data = self._transport.request(
            "PUT",
            f"/specifications/{sid}",
            auth_required=True,
            json=payload,
        )
        return SpecificationResponse.from_dict(data)

    def delete(self, specification_id: UUID | str) -> MessageResponse:
        """Soft-delete a specification via `DELETE /specifications/{specification_id}` (admin)."""
        sid = _format_resource_id(specification_id, "specification_id")
        data = self._transport.request(
            "DELETE",
            f"/specifications/{sid}",
            auth_required=True,
        )
        return MessageResponse.from_dict(data)
