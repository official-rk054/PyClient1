"""Unit tests for OpenAPI-aligned resource routes, schemas, and invariants."""

from __future__ import annotations

import json
from uuid import UUID

import httpx
import pytest
import respx

from pyclient import (
    CategoryResponse,
    MessageResponse,
    OrderCreate,
    OrderItemCreate,
    OrderResponse,
    OrderStatusUpdate,
    ProductClient,
    ProductResponse,
    ServerError,
    SpecificationResponse,
    TimeoutError as PyClientTimeoutError,
    UserResponse,
    ValidationError,
)

BASE_URL = "http://127.0.0.1:8000"
API_URL = f"{BASE_URL}/api/v1"
CAT_UUID = UUID("11111111-2222-3333-4444-555555555555")
PROD_UUID = UUID("22222222-3333-4444-5555-666666666666")
SPEC_UUID = UUID("33333333-4444-5555-6666-777777777777")
ORDER_UUID = UUID("44444444-5555-6666-7777-888888888888")
ITEM_UUID = UUID("55555555-6666-7777-8888-999999999999")
USER_UUID = UUID("66666666-7777-8888-9999-000000000000")
NOW_ISO = "2026-12-05T10:00:00Z"


def _cat_json() -> dict[str, object]:
    return {
        "category_id": str(CAT_UUID),
        "name": "Electronics",
        "description": "Devices",
        "created_at": NOW_ISO,
        "updated_at": NOW_ISO,
    }


def _prod_json() -> dict[str, object]:
    return {
        "product_id": str(PROD_UUID),
        "name": "Phone",
        "description": "Smartphone",
        "price_paise": 10000,
        "category_id": str(CAT_UUID),
        "is_active": True,
        "created_at": NOW_ISO,
        "updated_at": NOW_ISO,
    }


def _spec_json() -> dict[str, object]:
    return {
        "specification_id": str(SPEC_UUID),
        "product_id": str(PROD_UUID),
        "key": "ram",
        "value": "8GB",
    }


def _order_json(status: str = "pending") -> dict[str, object]:
    return {
        "order_id": str(ORDER_UUID),
        "user_id": str(USER_UUID),
        "status": status,
        "total_amount_paise": 10000,
        "items": [
            {
                "item_id": str(ITEM_UUID),
                "order_id": str(ORDER_UUID),
                "product_id": str(PROD_UUID),
                "quantity": 1,
                "unit_price_paise": 10000,
            }
        ],
        "created_at": NOW_ISO,
        "updated_at": NOW_ISO,
    }


def test_base_url_normalizes_api_v1_prefix() -> None:
    with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
        assert client.base_url == API_URL

    with ProductClient(base_url=API_URL, timeout=5.0) as client:
        assert client.base_url == API_URL


def test_categories_crud_routes_and_models() -> None:
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        list_route = mock.get("/categories").mock(return_value=httpx.Response(200, json=[_cat_json()]))
        mock.post("/categories").mock(return_value=httpx.Response(201, json=_cat_json()))
        mock.get(f"/categories/{CAT_UUID}").mock(return_value=httpx.Response(200, json=_cat_json()))
        mock.put(f"/categories/{CAT_UUID}").mock(return_value=httpx.Response(200, json=_cat_json()))
        mock.delete(f"/categories/{CAT_UUID}").mock(
            return_value=httpx.Response(200, json={"message": "Category deactivated"})
        )

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            client.set_basic_auth("user", "secret123")
            listed = client.categories.list(skip=0, limit=50)
            assert len(listed) == 1
            assert isinstance(listed[0], CategoryResponse)
            assert listed[0].category_id == CAT_UUID

            created = client.categories.create("Electronics", description="Devices")
            assert created.name == "Electronics"
            assert client.categories.get(CAT_UUID).category_id == CAT_UUID
            assert client.categories.update(CAT_UUID, name="Tech").category_id == CAT_UUID
            deleted = client.categories.delete(CAT_UUID)
            assert isinstance(deleted, MessageResponse)
            assert deleted.message == "Category deactivated"

        assert "skip=0" in str(list_route.calls[0].request.url)
        assert "limit=50" in str(list_route.calls[0].request.url)


def test_products_and_specifications_routes_and_models() -> None:
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        list_route = mock.get("/products").mock(return_value=httpx.Response(200, json=[_prod_json()]))
        mock.post("/products").mock(return_value=httpx.Response(201, json=_prod_json()))
        mock.get(f"/products/{PROD_UUID}").mock(return_value=httpx.Response(200, json=_prod_json()))
        mock.put(f"/products/{PROD_UUID}").mock(return_value=httpx.Response(200, json=_prod_json()))
        mock.delete(f"/products/{PROD_UUID}").mock(
            return_value=httpx.Response(200, json={"message": "Product soft-deleted"})
        )

        spec_list_route = mock.get(f"/products/{PROD_UUID}/specifications").mock(
            return_value=httpx.Response(200, json=[_spec_json()])
        )
        mock.post(f"/products/{PROD_UUID}/specifications").mock(
            return_value=httpx.Response(201, json=_spec_json())
        )
        mock.put(f"/specifications/{SPEC_UUID}").mock(
            return_value=httpx.Response(200, json=_spec_json())
        )
        mock.delete(f"/specifications/{SPEC_UUID}").mock(
            return_value=httpx.Response(200, json={"message": "Specification deleted"})
        )

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            client.set_basic_auth("user", "secret123")
            prods = client.products.list(
                name="laptop",
                category_id=CAT_UUID,
                include_inactive=True,
                skip=10,
                limit=25,
            )
            assert isinstance(prods[0], ProductResponse)
            assert prods[0].price_paise == 10000

            created = client.products.create(
                name="Phone", price_paise=10000, category_id=CAT_UUID, description="Smartphone"
            )
            assert created.product_id == PROD_UUID
            assert client.products.get(PROD_UUID).product_id == PROD_UUID
            assert client.products.update(PROD_UUID, price_paise=9500).product_id == PROD_UUID
            assert client.products.delete(PROD_UUID).message == "Product soft-deleted"

            specs = client.specifications.list_for_product(PROD_UUID, skip=0, limit=10)
            assert isinstance(specs[0], SpecificationResponse)
            assert specs[0].specification_id == SPEC_UUID
            assert (
                client.specifications.create_for_product(PROD_UUID, key="ram", value="8GB").key
                == "ram"
            )
            assert client.specifications.update(SPEC_UUID, value="16GB").specification_id == SPEC_UUID
            assert client.specifications.delete(SPEC_UUID).message == "Specification deleted"

        url_str = str(list_route.calls[0].request.url)
        assert "name=laptop" in url_str
        assert f"category_id={CAT_UUID}" in url_str
        assert "include_inactive=true" in url_str
        assert "skip=10" in url_str
        assert "limit=25" in url_str
        assert "limit=10" in str(spec_list_route.calls[0].request.url)


def test_orders_create_rejects_user_id_and_extra_fields_and_does_not_retry() -> None:
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        create_route = mock.post("/orders").mock(
            return_value=httpx.Response(500, json={"detail": "internal error"})
        )

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            client.set_basic_auth("user", "secret123")
            with pytest.raises(ValueError):
                client.orders.create([{"product_id": PROD_UUID, "quantity": 1, "user_id": "attacker"}])
            with pytest.raises(ValueError):
                client.orders.create([{"product_id": PROD_UUID, "quantity": 1, "extra": "bad"}])
            with pytest.raises(ValueError):
                client.orders.create([])

            with pytest.raises(ServerError):
                client.orders.create([OrderItemCreate(product_id=PROD_UUID, quantity=2)])

        assert create_route.call_count == 1
        sent = json.loads(create_route.calls[0].request.content)
        assert sent == {"items": [{"product_id": str(PROD_UUID), "quantity": 2}]}


def test_orders_create_does_not_retry_on_timeout() -> None:
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        create_route = mock.post("/orders").mock(
            side_effect=httpx.ReadTimeout("timed out")
        )

        with ProductClient(base_url=BASE_URL, timeout=2.0) as client:
            client.set_basic_auth("user", "secret123")
            with pytest.raises(PyClientTimeoutError):
                client.orders.create([{"product_id": PROD_UUID, "quantity": 1}])

        assert create_route.call_count == 1


@pytest.mark.parametrize(
    "bad_id",
    ["", " ", ".", "..", "not-a-uuid", "a/b", "a\\b", "a?b", "a#b", "a\nb"],
)
def test_invalid_uuid_resource_id_rejected(bad_id: str) -> None:
    with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
        with pytest.raises(ValueError):
            client.products.get(bad_id)


def test_pagination_bounds_validated() -> None:
    with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
        with pytest.raises(ValueError):
            client.categories.list(skip=-1)
        with pytest.raises(ValueError):
            client.categories.list(limit=0)
        with pytest.raises(ValueError):
            client.categories.list(limit=201)


def test_orders_read_update_delete_and_admin_user() -> None:
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        mock.post("/admin/users").mock(
            return_value=httpx.Response(
                201,
                json={
                    "user_id": str(USER_UUID),
                    "username": "newadmin",
                    "role": "admin",
                    "created_at": NOW_ISO,
                    "updated_at": NOW_ISO,
                },
            )
        )
        list_route = mock.get("/orders").mock(return_value=httpx.Response(200, json=[_order_json()]))
        mock.get(f"/orders/{ORDER_UUID}").mock(return_value=httpx.Response(200, json=_order_json()))
        update_route = mock.put(f"/orders/{ORDER_UUID}").mock(
            return_value=httpx.Response(200, json=_order_json("shipped"))
        )
        mock.delete(f"/orders/{ORDER_UUID}").mock(
            return_value=httpx.Response(200, json={"message": "Order cancelled"})
        )

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            client.set_basic_auth("admin", "secret123")
            created_user = client.auth.create_admin_user(
                "newadmin", "password123", role="admin"
            )
            assert isinstance(created_user, UserResponse)
            assert created_user.role == "admin"

            orders = client.orders.list(status="pending", skip=0, limit=20)
            assert isinstance(orders[0], OrderResponse)
            assert orders[0].order_id == ORDER_UUID

            assert client.orders.get(ORDER_UUID).order_id == ORDER_UUID
            updated = client.orders.update(ORDER_UUID, status="shipped")
            assert updated.status == "shipped"
            updated2 = client.orders.update(ORDER_UUID, status=OrderStatusUpdate(status="delivered"))
            assert updated2.status == "shipped"
            assert client.orders.delete(ORDER_UUID).message == "Order cancelled"

        assert "status=pending" in str(list_route.calls[0].request.url)
        assert json.loads(update_route.calls[0].request.content) == {"status": "shipped"}


def test_order_create_model_and_malformed_response_rejection() -> None:
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        create_route = mock.post("/orders").mock(return_value=httpx.Response(201, json=_order_json()))
        bad_prod = dict(_prod_json())
        bad_prod["is_active"] = "false"  # string instead of bool must fail
        mock.get(f"/products/{PROD_UUID}").mock(return_value=httpx.Response(200, json=bad_prod))

        bad_price_prod = dict(_prod_json())
        bad_price_prod["price_paise"] = True  # bool instead of int must fail
        mock.get(f"/products/{CAT_UUID}").mock(return_value=httpx.Response(200, json=bad_price_prod))

        bad_order = _order_json("unknown-status")
        mock.get(f"/orders/{ORDER_UUID}").mock(return_value=httpx.Response(200, json=bad_order))

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            client.set_basic_auth("user", "secret123")
            created = client.orders.create(
                OrderCreate(items=[OrderItemCreate(product_id=PROD_UUID, quantity=1)])
            )
            assert created.order_id == ORDER_UUID

            with pytest.raises(ValueError, match="is_active"):
                client.products.get(PROD_UUID)
            with pytest.raises(ValueError, match="price_paise"):
                client.products.get(CAT_UUID)
            with pytest.raises(ValueError, match="status"):
                client.orders.get(ORDER_UUID)

        assert create_route.call_count == 1


def test_strict_boolean_inputs_and_non_list_responses_rejected() -> None:
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        mock.get("/categories").mock(return_value=httpx.Response(200, json={"not": "a list"}))

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            client.set_basic_auth("user", "secret123")
            with pytest.raises(ValueError, match="include_inactive"):
                client.products.list(include_inactive="false")  # type: ignore[arg-type]
            with pytest.raises(ValueError, match="is_active"):
                client.products.update(PROD_UUID, is_active="true")  # type: ignore[arg-type]
            with pytest.raises(ValueError, match="must be a list"):
                client.categories.list()


def test_duplicate_product_http_400_validation_error() -> None:
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        mock.post("/products").mock(
            return_value=httpx.Response(400, json={"detail": "Product already exists"})
        )

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            client.set_basic_auth("admin", "secret123")
            with pytest.raises(ValidationError) as exc_info:
                client.products.create(
                    name="Phone",
                    price_paise=10000,
                    category_id=CAT_UUID,
                )

        assert exc_info.value.status_code == 400
        assert exc_info.value.detail == {"detail": "Product already exists"}
