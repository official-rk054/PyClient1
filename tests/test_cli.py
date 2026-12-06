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


def _prod_json(name: str = "Laptop", price_paise: int = 50000) -> dict[str, object]:
    return {
        "product_id": str(PROD_UUID),
        "name": name,
        "description": "Ultrabook",
        "price_paise": price_paise,
        "category_id": str(CAT_UUID),
        "is_active": True,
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
                "5",               # Menu: Exit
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
                "2",       # Exit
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
                "5",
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
