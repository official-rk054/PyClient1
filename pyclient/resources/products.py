"""Products resource interface (`/products`)."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from pyclient.models import (
    MessageResponse,
    ProductResponse,
    _require_bool,
    _require_list,
    parse_uuid,
    validate_pagination,
)
from pyclient.resources.base import BaseResource, _format_resource_id


class ProductsResource(BaseResource):
    """Client interface for `/products` endpoints."""

    def list(
        self,
        *,
        name: Optional[str] = None,
        category_id: Optional[UUID | str] = None,
        include_inactive: bool = False,
        skip: int = 0,
        limit: int = 100,
    ) -> list[ProductResponse]:
        """List/search products via `GET /products` (authenticated)."""
        params: dict[str, object] = {
            **validate_pagination(skip, limit),
            "include_inactive": _require_bool(include_inactive, "include_inactive"),
        }
        if name is not None:
            if not isinstance(name, str):
                raise ValueError("name must be a string.")
            cleaned_name = name.strip()
            if cleaned_name:
                params["name"] = cleaned_name
        if category_id is not None:
            params["category_id"] = str(parse_uuid(category_id, "category_id"))

        data = self._transport.request(
            "GET",
            "/products",
            auth_required=True,
            params=params,
        )
        return [ProductResponse.from_dict(item) for item in _require_list(data, "ProductResponse list")]

    def create(
        self,
        *,
        name: str,
        price_paise: int,
        category_id: UUID | str,
        description: str = "",
    ) -> ProductResponse:
        """Create a product via `POST /products` (admin)."""
        if not (1 <= len(name) <= 150):
            raise ValueError("name must be between 1 and 150 characters.")
        if len(description) > 2000:
            raise ValueError("description must be at most 2000 characters.")
        if isinstance(price_paise, bool) or not isinstance(price_paise, int) or price_paise <= 0:
            raise ValueError("price_paise must be a positive integer.")
        cid = str(parse_uuid(category_id, "category_id"))

        data = self._transport.request(
            "POST",
            "/products",
            auth_required=True,
            json={
                "name": name,
                "description": description,
                "price_paise": price_paise,
                "category_id": cid,
            },
        )
        return ProductResponse.from_dict(data)

    def get(self, product_id: UUID | str) -> ProductResponse:
        """Retrieve a product via `GET /products/{product_id}` (authenticated)."""
        pid = _format_resource_id(product_id, "product_id")
        data = self._transport.request(
            "GET",
            f"/products/{pid}",
            auth_required=True,
        )
        return ProductResponse.from_dict(data)

    def update(
        self,
        product_id: UUID | str,
        *,
        name: Optional[str] = None,
        description: Optional[str] = None,
        price_paise: Optional[int] = None,
        category_id: Optional[UUID | str] = None,
        is_active: Optional[bool] = None,
    ) -> ProductResponse:
        """Update a product via `PUT /products/{product_id}` (admin)."""
        pid = _format_resource_id(product_id, "product_id")
        payload: dict[str, object] = {}
        if name is not None:
            if not (1 <= len(name) <= 150):
                raise ValueError("name must be between 1 and 150 characters.")
            payload["name"] = name
        if description is not None:
            if len(description) > 2000:
                raise ValueError("description must be at most 2000 characters.")
            payload["description"] = description
        if price_paise is not None:
            if isinstance(price_paise, bool) or not isinstance(price_paise, int) or price_paise <= 0:
                raise ValueError("price_paise must be a positive integer.")
            payload["price_paise"] = price_paise
        if category_id is not None:
            payload["category_id"] = str(parse_uuid(category_id, "category_id"))
        if is_active is not None:
            payload["is_active"] = _require_bool(is_active, "is_active")

        data = self._transport.request(
            "PUT",
            f"/products/{pid}",
            auth_required=True,
            json=payload,
        )
        return ProductResponse.from_dict(data)

    def delete(self, product_id: UUID | str) -> MessageResponse:
        """Soft-delete a product via `DELETE /products/{product_id}` (admin)."""
        pid = _format_resource_id(product_id, "product_id")
        data = self._transport.request(
            "DELETE",
            f"/products/{pid}",
            auth_required=True,
        )
        return MessageResponse.from_dict(data)
