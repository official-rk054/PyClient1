"""Categories resource interface (`/categories`)."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from pyclient.models import (
    CategoryResponse,
    MessageResponse,
    _require_list,
    validate_pagination,
)
from pyclient.resources.base import BaseResource, _format_resource_id


class CategoriesResource(BaseResource):
    """Client interface for `/categories` endpoints."""

    def list(self, *, skip: int = 0, limit: int = 100) -> list[CategoryResponse]:
        """List categories via `GET /categories` (authenticated)."""
        params = validate_pagination(skip, limit)
        data = self._transport.request(
            "GET",
            "/categories",
            auth_required=True,
            params=params,
        )
        return [CategoryResponse.from_dict(item) for item in _require_list(data, "CategoryResponse list")]

    def create(self, name: str, *, description: str = "") -> CategoryResponse:
        """Create a category via `POST /categories` (admin)."""
        if not (1 <= len(name) <= 100):
            raise ValueError("name must be between 1 and 100 characters.")
        if len(description) > 500:
            raise ValueError("description must be at most 500 characters.")

        data = self._transport.request(
            "POST",
            "/categories",
            auth_required=True,
            json={"name": name, "description": description},
        )
        return CategoryResponse.from_dict(data)

    def get(self, category_id: UUID | str) -> CategoryResponse:
        """Retrieve a category via `GET /categories/{category_id}` (authenticated)."""
        cid = _format_resource_id(category_id, "category_id")
        data = self._transport.request(
            "GET",
            f"/categories/{cid}",
            auth_required=True,
        )
        return CategoryResponse.from_dict(data)

    def update(
        self,
        category_id: UUID | str,
        *,
        name: Optional[str] = None,
        description: Optional[str] = None,
    ) -> CategoryResponse:
        """Update a category via `PUT /categories/{category_id}` (admin)."""
        cid = _format_resource_id(category_id, "category_id")
        payload: dict[str, object] = {}
        if name is not None:
            if not (1 <= len(name) <= 100):
                raise ValueError("name must be between 1 and 100 characters.")
            payload["name"] = name
        if description is not None:
            if len(description) > 500:
                raise ValueError("description must be at most 500 characters.")
            payload["description"] = description

        data = self._transport.request(
            "PUT",
            f"/categories/{cid}",
            auth_required=True,
            json=payload,
        )
        return CategoryResponse.from_dict(data)

    def delete(self, category_id: UUID | str) -> MessageResponse:
        """Soft-delete a category via `DELETE /categories/{category_id}` (admin)."""
        cid = _format_resource_id(category_id, "category_id")
        data = self._transport.request(
            "DELETE",
            f"/categories/{cid}",
            auth_required=True,
        )
        return MessageResponse.from_dict(data)
