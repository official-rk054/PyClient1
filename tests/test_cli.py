"""Unit tests for the interactive PyClient CLI."""

from __future__ import annotations

import io
import json
from uuid import UUID

import httpx
import respx

from pyclient import ProductClient
from pyclient.cli import run_cli

BASE_URL = "http://127.0.0.1:8000"
API_URL = f"{BASE_URL}/api/v1"
USER_UUID = UUID("11111111-2222-3333-4444-555555555555")
CAT_UUID = UUID("22222222-3333-4444-5555-666666666666")
PROD_UUID = UUID("33333333-4444-5555-6666-777777777777")
PROD_UUID_2 = UUID("44444444-5555-6666-7777-888888888888")
ORDER_UUID = UUID("55555555-6666-7777-8888-999999999999")
ITEM_UUID_1 = UUID("66666666-7777-8888-9999-000000000001")
ITEM_UUID_2 = UUID("66666666-7777-8888-9999-000000000002")
NOW_ISO = "2026-12-05T10:00:00Z"


def _user_json(role: str = "admin") -> dict[str, object]:
    return {
        "user_id": str(USER_UUID),
        "username": "alice",
        "role": role,
        "created_at": NOW_ISO,
        "updated_at": NOW_ISO,
    }


def _cat_json() -> dict[str, object]:
    return {
        "category_id": str(CAT_UUID),
        "name": "Electronics",
        "description": "Devices",
        "created_at": NOW_ISO,
        "updated_at": NOW_ISO,
    }


def _prod_json(
    name: str = "Laptop",
    price_paise: int = 50000,
    product_id: UUID = PROD_UUID,
) -> dict[str, object]:
    return {
        "product_id": str(product_id),
        "name": name,
        "description": "Ultrabook",
        "price_paise": price_paise,
        "category_id": str(CAT_UUID),
        "is_active": True,
        "created_at": NOW_ISO,
        "updated_at": NOW_ISO,
    }


def _order_json(
    *,
    status: str = "pending",
    total_amount_paise: int = 104500,
    items: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    if items is None:
        items = [
            {
                "item_id": str(ITEM_UUID_1),
                "order_id": str(ORDER_UUID),
                "product_id": str(PROD_UUID),
                "quantity": 2,
                "unit_price_paise": 50000,
            },
            {
                "item_id": str(ITEM_UUID_2),
                "order_id": str(ORDER_UUID),
                "product_id": str(PROD_UUID_2),
                "quantity": 3,
                "unit_price_paise": 1500,
            },
        ]
    return {
        "order_id": str(ORDER_UUID),
        "user_id": str(USER_UUID),
        "status": status,
        "total_amount_paise": total_amount_paise,
        "items": items,
        "created_at": NOW_ISO,
        "updated_at": NOW_ISO,
    }


def _make_inputs(answers: list[str]):
    it = iter(answers)
    return lambda _prompt="": next(it)


def test_cli_admin_create_modify_search_delete_and_exit() -> None:
    out = io.StringIO()
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        mock.get("/auth/me").mock(return_value=httpx.Response(200, json=_user_json("admin")))
        mock.get("/categories").mock(return_value=httpx.Response(200, json=[_cat_json()]))
        create_route = mock.post("/products").mock(
            return_value=httpx.Response(201, json=_prod_json())
        )
        update_route = mock.put(f"/products/{PROD_UUID}").mock(
            return_value=httpx.Response(200, json=_prod_json(price_paise=55000))
        )
        search_route = mock.get("/products").mock(
            return_value=httpx.Response(200, json=[_prod_json(price_paise=55000)])
        )
        delete_route = mock.delete(f"/products/{PROD_UUID}").mock(
            return_value=httpx.Response(200, json={"message": "Product soft-deleted"})
        )

        inputs = _make_inputs(
            [
                BASE_URL,          # Backend URL
                "alice",           # Username
                "1",               # Menu: Create Product
                "Laptop",          # Name
                "Ultrabook",       # Description
                "invalid",         # Invalid integer price (recovers)
                "-5",              # Negative price (recovers)
                "50000",           # Valid integer price_paise
                "1",               # Category selection #1
                "2",               # Menu: Modify Product
                str(PROD_UUID),    # Product ID
                "",                # Keep name
                "",                # Keep description
                "55000",           # New price_paise
                "n",               # Do not change category
                "",                # Keep active status
                "4",               # Menu: Search Product
                "Laptop",          # Name filter
                "n",               # Do not filter by category
                "n",               # Exclude inactive
                "",                # Default skip
                "",                # Default limit
                "3",               # Menu: Delete Product
                str(PROD_UUID),    # Product ID
                "y",               # Confirm delete
                "6",               # Menu: Exit
            ]
        )

        code = run_cli(
            input_fn=inputs,
            password_fn=lambda _p="": "secret123",
            output=out,
            client_factory=lambda url: ProductClient(base_url=url, timeout=5.0),
        )

    assert code == 0
    text = out.getvalue()
    assert "secret123" not in text
    assert "1. Create Product" in text
    assert "5. Manage Orders" in text
    assert "6. Exit" in text
    assert "Product created successfully" in text
    assert "Product updated successfully" in text
    assert "Found 1 product(s):" in text
    assert "Success: Product soft-deleted" in text
    assert json.loads(create_route.calls[0].request.content)["price_paise"] == 50000
    assert json.loads(update_route.calls[0].request.content) == {"price_paise": 55000}
    assert "name=Laptop" in str(search_route.calls[0].request.url)
    assert delete_route.called


def test_cli_user_menu_hides_admin_options_and_handles_invalid_choice() -> None:
    out = io.StringIO()
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        mock.get("/auth/me").mock(return_value=httpx.Response(200, json=_user_json("user")))
        mock.get("/products").mock(return_value=httpx.Response(200, json=[_prod_json()]))

        inputs = _make_inputs(
            [
                BASE_URL,
                "bob",
                "9",       # Invalid selection
                "1",       # Search Product
                "",        # No name filter
                "n",       # No category filter
                "n",       # Active only
                "",        # Default skip
                "",        # Default limit
                "4",       # Exit
            ]
        )

        code = run_cli(
            input_fn=inputs,
            password_fn=lambda _p="": "userpass",
            output=out,
            client_factory=lambda url: ProductClient(base_url=url, timeout=5.0),
        )

    assert code == 0
    text = out.getvalue()
    assert "Create Product" not in text
    assert "Order Products" in text
    assert "My Orders" in text
    assert "Invalid menu selection" in text
    assert "Found 1 product(s):" in text


def test_cli_handles_duplicate_product_400_and_auth_failure() -> None:
    out_auth = io.StringIO()
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        mock.get("/auth/me").mock(
            return_value=httpx.Response(401, json={"detail": "Invalid credentials"})
        )
        code = run_cli(
            input_fn=_make_inputs([BASE_URL, "alice"]),
            password_fn=lambda _p="": "wrong-pass",
            output=out_auth,
            client_factory=lambda url: ProductClient(base_url=url, timeout=5.0),
        )
    assert code == 1
    assert "Authentication failed (401): Invalid credentials" in out_auth.getvalue()
    assert "wrong-pass" not in out_auth.getvalue()

    out_dup = io.StringIO()
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        mock.get("/auth/me").mock(return_value=httpx.Response(200, json=_user_json("admin")))
        mock.get("/categories").mock(return_value=httpx.Response(200, json=[_cat_json()]))
        mock.post("/products").mock(
            return_value=httpx.Response(400, json={"detail": "Product already exists"})
        )

        inputs = _make_inputs(
            [
                BASE_URL,
                "alice",
                "1",
                "Laptop",
                "Ultrabook",
                "50000",
                "1",
                "6",
            ]
        )
        code = run_cli(
            input_fn=inputs,
            password_fn=lambda _p="": "secret123",
            output=out_dup,
            client_factory=lambda url: ProductClient(base_url=url, timeout=5.0),
        )
    assert code == 0
    assert "Validation error (400): Product already exists" in out_dup.getvalue()


def test_cli_user_order_products_multi_item_and_input_recovery() -> None:
    out = io.StringIO()
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        mock.get("/auth/me").mock(return_value=httpx.Response(200, json=_user_json("user")))
        products_route = mock.get("/products").mock(
            return_value=httpx.Response(
                200,
                json=[
                    _prod_json(),
                    _prod_json(name="Mouse", price_paise=1500, product_id=PROD_UUID_2),
                ],
            )
        )
        order_route = mock.post("/orders").mock(
            return_value=httpx.Response(201, json=_order_json())
        )

        inputs = _make_inputs(
            [
                BASE_URL,
                "bob",
                "2",               # Menu: Order Products
                "bad-id",          # Invalid product selection (recovers)
                "99",              # Out-of-range product selection (recovers)
                "1",               # Select Laptop by 1-based index
                "abc",             # Invalid integer quantity (recovers)
                "0",               # Below min quantity (recovers)
                "1001",            # Above max quantity (recovers)
                "2",               # Valid quantity
                "y",               # Add another item
                str(PROD_UUID_2),  # Select Mouse by UUID
                "3",               # Valid quantity
                "n",               # Finish adding items
                "4",               # Menu: Exit
            ]
        )

        code = run_cli(
            input_fn=inputs,
            password_fn=lambda _p="": "userpass",
            output=out,
            client_factory=lambda url: ProductClient(base_url=url, timeout=5.0),
        )

    assert code == 0
    text = out.getvalue()
    products_url = str(products_route.calls[0].request.url)
    assert "include_inactive=false" in products_url
    assert "skip=0" in products_url
    assert "limit=100" in products_url

    payload = json.loads(order_route.calls[0].request.content)
    assert "user_id" not in payload
    assert payload == {
        "items": [
            {"product_id": str(PROD_UUID), "quantity": 2},
            {"product_id": str(PROD_UUID_2), "quantity": 3},
        ]
    }
    assert "Enter a valid product number or UUID." in text
    assert "Choice must be between 1 and 2." in text
    assert "Order placed successfully:" in text
    assert f"order_id={ORDER_UUID}" in text
    assert f"product_id={PROD_UUID} | quantity=2 | unit_price_paise=50000" in text
    assert f"product_id={PROD_UUID_2} | quantity=3 | unit_price_paise=1500" in text


def test_cli_user_order_products_empty_catalog() -> None:
    out = io.StringIO()
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        mock.get("/auth/me").mock(return_value=httpx.Response(200, json=_user_json("user")))
        mock.get("/products").mock(return_value=httpx.Response(200, json=[]))

        inputs = _make_inputs(
            [
                BASE_URL,
                "bob",
                "2",  # Menu: Order Products
                "4",  # Menu: Exit
            ]
        )

        code = run_cli(
            input_fn=inputs,
            password_fn=lambda _p="": "userpass",
            output=out,
            client_factory=lambda url: ProductClient(base_url=url, timeout=5.0),
        )

    assert code == 0
    assert "No active products available to order." in out.getvalue()


def test_cli_user_my_orders_filter_pagination_and_empty() -> None:
    out = io.StringIO()
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        mock.get("/auth/me").mock(return_value=httpx.Response(200, json=_user_json("user")))
        orders_route = mock.get("/orders").mock(
            side_effect=[
                httpx.Response(200, json=[_order_json(status="pending")]),
                httpx.Response(200, json=[]),
            ]
        )

        inputs = _make_inputs(
            [
                BASE_URL,
                "bob",
                "3",        # Menu: My Orders
                "bogus",    # Invalid status filter (recovers)
                "pending",  # Valid status filter
                "10",       # Skip
                "25",       # Limit
                "3",        # Menu: My Orders (empty result)
                "",         # Blank status (all)
                "",         # Default skip (0)
                "",         # Default limit (100)
                "4",        # Menu: Exit
            ]
        )

        code = run_cli(
            input_fn=inputs,
            password_fn=lambda _p="": "userpass",
            output=out,
            client_factory=lambda url: ProductClient(base_url=url, timeout=5.0),
        )

    assert code == 0
    text = out.getvalue()
    assert "Invalid status." in text
    assert "Found 1 order(s):" in text
    assert f"order_id={ORDER_UUID} | status=pending | total_amount_paise=104500" in text
    assert f"product_id={PROD_UUID} | quantity=2 | unit_price_paise=50000" in text
    assert f"product_id={PROD_UUID_2} | quantity=3 | unit_price_paise=1500" in text
    assert "No orders found." in text

    first_url = str(orders_route.calls[0].request.url)
    assert "status=pending" in first_url
    assert "skip=10" in first_url
    assert "limit=25" in first_url

    second_url = str(orders_route.calls[1].request.url)
    assert "status=" not in second_url
    assert "skip=0" in second_url
    assert "limit=100" in second_url


def test_cli_admin_manage_orders_list_view_update_delete_and_back() -> None:
    out = io.StringIO()
    with respx.mock(base_url=API_URL, assert_all_called=True) as mock:
        mock.get("/auth/me").mock(return_value=httpx.Response(200, json=_user_json("admin")))
        list_route = mock.get("/orders").mock(
            return_value=httpx.Response(200, json=[_order_json(status="pending")])
        )
        get_route = mock.get(f"/orders/{ORDER_UUID}").mock(
            side_effect=[
                httpx.Response(200, json=_order_json(status="pending")),
                httpx.Response(404, json={"detail": "Order not found"}),
            ]
        )
        update_route = mock.put(f"/orders/{ORDER_UUID}").mock(
            return_value=httpx.Response(200, json=_order_json(status="shipped"))
        )
        delete_route = mock.delete(f"/orders/{ORDER_UUID}").mock(
            return_value=httpx.Response(200, json={"message": "Order deleted"})
        )

        inputs = _make_inputs(
            [
                BASE_URL,
                "alice",
                "5",               # Admin Menu: Manage Orders
                "9",               # Invalid submenu selection (recovers)
                "1",               # Manage Orders: List Orders
                "",                # Blank status (all)
                "",                # Default skip
                "",                # Default limit
                "2",               # Manage Orders: View Order by ID (valid)
                str(ORDER_UUID),
                "2",               # Manage Orders: View Order by ID (404 recovery)
                str(ORDER_UUID),
                "3",               # Manage Orders: Update Order Status
                str(ORDER_UUID),
                "bogus",           # Invalid status (recovers)
                "shipped",         # Valid status
                "4",               # Manage Orders: Delete Order (cancel)
                str(ORDER_UUID),
                "n",               # Cancel delete
                "4",               # Manage Orders: Delete Order (confirm)
                str(ORDER_UUID),
                "y",               # Confirm delete
                "5",               # Manage Orders: Back to Admin Menu
                "6",               # Admin Menu: Exit
            ]
        )

        code = run_cli(
            input_fn=inputs,
            password_fn=lambda _p="": "secret123",
            output=out,
            client_factory=lambda url: ProductClient(base_url=url, timeout=5.0),
        )

    assert code == 0
    text = out.getvalue()

    assert "--- Manage Orders ---" in text
    assert "Invalid menu selection. Please try again." in text

    # List Orders output includes user_id and ordered items
    assert "Found 1 order(s):" in text
    assert (
        f"order_id={ORDER_UUID} | status=pending | total_amount_paise=104500 "
        f"| created_at=2026-12-05 10:00:00+00:00 | user_id={USER_UUID}"
    ) in text
    assert f"product_id={PROD_UUID} | quantity=2 | unit_price_paise=50000" in text
    assert f"product_id={PROD_UUID_2} | quantity=3 | unit_price_paise=1500" in text
    assert list_route.call_count == 1

    # View Order by ID + 404 NotFoundError recovery staying in Manage Orders menu
    assert "Order details:" in text
    assert "Not found (404): Order not found" in text
    assert get_route.call_count == 2

    # Update Order Status: invalid status recovery + PUT payload
    assert "Invalid status." in text
    assert "Order updated successfully:" in text
    assert f"order_id={ORDER_UUID} | status=shipped" in text
    assert json.loads(update_route.calls[0].request.content) == {"status": "shipped"}

    # Delete Order: cancel and confirm
    assert "Delete cancelled." in text
    assert "Success: Order deleted" in text
    assert delete_route.call_count == 1

    # Back to Admin Menu and Exit
    assert "Goodbye." in text
