"""Typed request and response models aligned with the backend OpenAPI schema."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Mapping, Sequence
from uuid import UUID

UserRole = Literal["user", "admin"]
OrderStatus = Literal["pending", "confirmed", "shipped", "delivered", "cancelled"]

VALID_USER_ROLES: frozenset[str] = frozenset({"user", "admin"})
VALID_ORDER_STATUSES: frozenset[str] = frozenset(
    {"pending", "confirmed", "shipped", "delivered", "cancelled"}
)


def _require_mapping(data: Any, model_name: str) -> Mapping[str, Any]:
    if not isinstance(data, Mapping):
        raise ValueError(f"{model_name} payload must be a mapping.")
    return data


def _require_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")
    return value


def _require_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer.")
    return value


def _require_bool(value: Any, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a boolean.")
    return value


def _require_list(value: Any, field_name: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a list.")
    return value


def _contains_key(value: Any, target_key: str) -> bool:
    """Recursively check whether any nested mapping contains `target_key`."""
    if isinstance(value, Mapping):
        for key, item in value.items():
            if str(key) == target_key or _contains_key(item, target_key):
                return True
    elif isinstance(value, (list, tuple)):
        return any(_contains_key(item, target_key) for item in value)
    return False


def parse_uuid(value: UUID | str, field_name: str = "id") -> UUID:
    """Validate and parse a UUID value."""
    if isinstance(value, UUID):
        return value
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a valid UUID.")
    raw = value.strip()
    if not raw:
        raise ValueError(f"{field_name} must be a valid UUID.")
    try:
        return UUID(raw)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a valid UUID.") from exc


def parse_datetime(value: datetime | str, field_name: str = "timestamp") -> datetime:
    """Parse an ISO-8601 datetime string or return an existing datetime."""
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be an ISO-8601 datetime string.")
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a valid ISO-8601 datetime string.") from exc


def validate_pagination(skip: int, limit: int) -> dict[str, int]:
    """Validate OpenAPI pagination bounds (`skip >= 0`, `1 <= limit <= 200`)."""
    if isinstance(skip, bool) or not isinstance(skip, int) or skip < 0:
        raise ValueError("skip must be an integer >= 0.")
    if isinstance(limit, bool) or not isinstance(limit, int) or not (1 <= limit <= 200):
        raise ValueError("limit must be an integer between 1 and 200.")
    return {"skip": skip, "limit": limit}


@dataclass(frozen=True)
class MessageResponse:
    """Simple confirmation message response (`MessageResponse`)."""

    message: str

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MessageResponse:
        mapping = _require_mapping(data, "MessageResponse")
        return cls(message=_require_str(mapping.get("message"), "message"))


@dataclass(frozen=True)
class UserResponse:
    """Public user representation (`UserResponse`)."""

    user_id: UUID
    username: str
    role: UserRole
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> UserResponse:
        mapping = _require_mapping(data, "UserResponse")
        role = _require_str(mapping.get("role"), "role")
        if role not in VALID_USER_ROLES:
            raise ValueError(f"role must be one of {sorted(VALID_USER_ROLES)}.")
        return cls(
            user_id=parse_uuid(mapping.get("user_id"), "user_id"),  # type: ignore[arg-type]
            username=_require_str(mapping.get("username"), "username"),
            role=role,  # type: ignore[arg-type]
            created_at=parse_datetime(mapping.get("created_at"), "created_at"),  # type: ignore[arg-type]
            updated_at=parse_datetime(mapping.get("updated_at"), "updated_at"),  # type: ignore[arg-type]
        )


@dataclass(frozen=True)
class TokenResponse:
    """Authentication token response (`TokenResponse`)."""

    access_token: str
    token_type: str
    expires_in: int
    user: UserResponse

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> TokenResponse:
        mapping = _require_mapping(data, "TokenResponse")
        access_token = _require_str(mapping.get("access_token"), "access_token")
        if not access_token.strip():
            raise ValueError("access_token must be a non-empty string.")
        token_type = _require_str(mapping.get("token_type", "bearer"), "token_type")
        if token_type != "bearer":
            raise ValueError("token_type must be 'bearer'.")
        return cls(
            access_token=access_token,
            token_type=token_type,
            expires_in=_require_int(mapping.get("expires_in"), "expires_in"),
            user=UserResponse.from_dict(mapping.get("user")),  # type: ignore[arg-type]
        )


@dataclass(frozen=True)
class CategoryResponse:
    """Category representation (`CategoryResponse`)."""

    category_id: UUID
    name: str
    description: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CategoryResponse:
        mapping = _require_mapping(data, "CategoryResponse")
        return cls(
            category_id=parse_uuid(mapping.get("category_id"), "category_id"),  # type: ignore[arg-type]
            name=_require_str(mapping.get("name"), "name"),
            description=_require_str(mapping.get("description"), "description"),
            created_at=parse_datetime(mapping.get("created_at"), "created_at"),  # type: ignore[arg-type]
            updated_at=parse_datetime(mapping.get("updated_at"), "updated_at"),  # type: ignore[arg-type]
        )


@dataclass(frozen=True)
class ProductResponse:
    """Product representation (`ProductResponse`)."""

    product_id: UUID
    name: str
    description: str
    price_paise: int
    category_id: UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ProductResponse:
        mapping = _require_mapping(data, "ProductResponse")
        return cls(
            product_id=parse_uuid(mapping.get("product_id"), "product_id"),  # type: ignore[arg-type]
            name=_require_str(mapping.get("name"), "name"),
            description=_require_str(mapping.get("description"), "description"),
            price_paise=_require_int(mapping.get("price_paise"), "price_paise"),
            category_id=parse_uuid(mapping.get("category_id"), "category_id"),  # type: ignore[arg-type]
            is_active=_require_bool(mapping.get("is_active"), "is_active"),
            created_at=parse_datetime(mapping.get("created_at"), "created_at"),  # type: ignore[arg-type]
            updated_at=parse_datetime(mapping.get("updated_at"), "updated_at"),  # type: ignore[arg-type]
        )


@dataclass(frozen=True)
class SpecificationResponse:
    """Product specification representation (`SpecificationResponse`)."""

    specification_id: UUID
    product_id: UUID
    key: str
    value: str

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SpecificationResponse:
        mapping = _require_mapping(data, "SpecificationResponse")
        return cls(
            specification_id=parse_uuid(mapping.get("specification_id"), "specification_id"),  # type: ignore[arg-type]
            product_id=parse_uuid(mapping.get("product_id"), "product_id"),  # type: ignore[arg-type]
            key=_require_str(mapping.get("key"), "key"),
            value=_require_str(mapping.get("value"), "value"),
        )


@dataclass(frozen=True)
class OrderItemCreate:
    """Line item input for creating an order (`OrderItemCreate`)."""

    product_id: UUID | str
    quantity: int

    def to_dict(self) -> dict[str, Any]:
        pid = parse_uuid(self.product_id, "product_id")
        if isinstance(self.quantity, bool) or not isinstance(self.quantity, int) or not (1 <= self.quantity <= 1000):
            raise ValueError("quantity must be an integer between 1 and 1000.")
        return {"product_id": str(pid), "quantity": self.quantity}


@dataclass(frozen=True)
class OrderCreate:
    """Request payload for placing a new order (`OrderCreate`)."""

    items: Sequence[OrderItemCreate | Mapping[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        if not (1 <= len(self.items) <= 100):
            raise ValueError("items must contain between 1 and 100 line items.")

        normalized_items: list[dict[str, Any]] = []
        for item in self.items:
            if isinstance(item, OrderItemCreate):
                normalized_items.append(item.to_dict())
            elif isinstance(item, Mapping):
                if _contains_key(item, "user_id"):
                    raise ValueError(
                        "Caller-supplied 'user_id' is not permitted; order ownership is derived from JWT."
                    )
                if set(item.keys()) != {"product_id", "quantity"}:
                    raise ValueError(
                        "Each order item must contain only 'product_id' and 'quantity'."
                    )
                normalized_items.append(
                    OrderItemCreate(
                        product_id=item["product_id"],
                        quantity=item["quantity"],
                    ).to_dict()
                )
            else:
                raise TypeError("Each order item must be an OrderItemCreate or mapping.")
        return {"items": normalized_items}


@dataclass(frozen=True)
class OrderStatusUpdate:
    """Request payload for updating an order's status (`OrderStatusUpdate`)."""

    status: OrderStatus

    def to_dict(self) -> dict[str, str]:
        if not isinstance(self.status, str) or self.status not in VALID_ORDER_STATUSES:
            raise ValueError(f"status must be one of {sorted(VALID_ORDER_STATUSES)}.")
        return {"status": self.status}


@dataclass(frozen=True)
class OrderItemResponse:
    """Order line item representation (`OrderItemResponse`)."""

    item_id: UUID
    order_id: UUID
    product_id: UUID
    quantity: int
    unit_price_paise: int

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrderItemResponse:
        mapping = _require_mapping(data, "OrderItemResponse")
        return cls(
            item_id=parse_uuid(mapping.get("item_id"), "item_id"),  # type: ignore[arg-type]
            order_id=parse_uuid(mapping.get("order_id"), "order_id"),  # type: ignore[arg-type]
            product_id=parse_uuid(mapping.get("product_id"), "product_id"),  # type: ignore[arg-type]
            quantity=_require_int(mapping.get("quantity"), "quantity"),
            unit_price_paise=_require_int(mapping.get("unit_price_paise"), "unit_price_paise"),
        )


@dataclass(frozen=True)
class OrderResponse:
    """Order representation (`OrderResponse`)."""

    order_id: UUID
    user_id: UUID
    status: OrderStatus
    total_amount_paise: int
    items: list[OrderItemResponse]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrderResponse:
        mapping = _require_mapping(data, "OrderResponse")
        status = _require_str(mapping.get("status"), "status")
        if status not in VALID_ORDER_STATUSES:
            raise ValueError(f"status must be one of {sorted(VALID_ORDER_STATUSES)}.")
        raw_items = _require_list(mapping.get("items"), "items")
        return cls(
            order_id=parse_uuid(mapping.get("order_id"), "order_id"),  # type: ignore[arg-type]
            user_id=parse_uuid(mapping.get("user_id"), "user_id"),  # type: ignore[arg-type]
            status=status,  # type: ignore[arg-type]
            total_amount_paise=_require_int(mapping.get("total_amount_paise"), "total_amount_paise"),
            items=[OrderItemResponse.from_dict(item) for item in raw_items],
            created_at=parse_datetime(mapping.get("created_at"), "created_at"),  # type: ignore[arg-type]
            updated_at=parse_datetime(mapping.get("updated_at"), "updated_at"),  # type: ignore[arg-type]
        )
