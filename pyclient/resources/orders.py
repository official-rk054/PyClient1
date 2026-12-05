"""Orders resource interface (`/orders`)."""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence
from uuid import UUID

from pyclient.models import (
    VALID_ORDER_STATUSES,
    MessageResponse,
    OrderCreate,
    OrderItemCreate,
    OrderResponse,
    OrderStatus,
    OrderStatusUpdate,
    _require_list,
    validate_pagination,
)
from pyclient.resources.base import BaseResource, _format_resource_id


class OrdersResource(BaseResource):
    """Client interface for `/orders` endpoints."""

    def create(
        self,
        items: Sequence[OrderItemCreate | Mapping[str, Any]] | OrderCreate,
    ) -> OrderResponse:
        """Create an order via `POST /orders` (authenticated).

        Accepts either an `OrderCreate` model or a sequence of items containing
        `product_id` and `quantity` only. Order ownership is derived by the
        server from the authenticated JWT; caller-supplied `user_id` is
        rejected and `POST` requests are never retried automatically.
        """
        payload = items.to_dict() if isinstance(items, OrderCreate) else OrderCreate(items).to_dict()
        data = self._transport.request(
            "POST",
            "/orders",
            auth_required=True,
            json=payload,
        )
        return OrderResponse.from_dict(data)

    def list(
        self,
        *,
        status: Optional[OrderStatus] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> list[OrderResponse]:
        """List orders via `GET /orders` (authenticated)."""
        params: dict[str, object] = validate_pagination(skip, limit)
        if status is not None:
            if status not in VALID_ORDER_STATUSES:
                raise ValueError(f"status must be one of {sorted(VALID_ORDER_STATUSES)}.")
            params["status"] = status

        data = self._transport.request(
            "GET",
            "/orders",
            auth_required=True,
            params=params,
        )
        return [OrderResponse.from_dict(item) for item in _require_list(data, "OrderResponse list")]

    def get(self, order_id: UUID | str) -> OrderResponse:
        """Retrieve an order via `GET /orders/{order_id}` (owner or admin)."""
        oid = _format_resource_id(order_id, "order_id")
        data = self._transport.request(
            "GET",
            f"/orders/{oid}",
            auth_required=True,
        )
        return OrderResponse.from_dict(data)

    def update(
        self,
        order_id: UUID | str,
        *,
        status: OrderStatus | OrderStatusUpdate,
    ) -> OrderResponse:
        """Update an order's status via `PUT /orders/{order_id}` (admin)."""
        oid = _format_resource_id(order_id, "order_id")
        payload = (
            status.to_dict()
            if isinstance(status, OrderStatusUpdate)
            else OrderStatusUpdate(status=status).to_dict()
        )

        data = self._transport.request(
            "PUT",
            f"/orders/{oid}",
            auth_required=True,
            json=payload,
        )
        return OrderResponse.from_dict(data)

    def delete(self, order_id: UUID | str) -> MessageResponse:
        """Soft-delete an order via `DELETE /orders/{order_id}` (admin)."""
        oid = _format_resource_id(order_id, "order_id")
        data = self._transport.request(
            "DELETE",
            f"/orders/{oid}",
            auth_required=True,
        )
        return MessageResponse.from_dict(data)
