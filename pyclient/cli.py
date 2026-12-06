"""Interactive command-line interface for PyClient."""

from __future__ import annotations

import getpass
from typing import Callable, Optional, TextIO
import sys

from pyclient.client import ProductClient
from pyclient.exceptions import (
    APIError,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NetworkError,
    NotFoundError,
    PyClientError,
    ServerError,
    TimeoutError as PyClientTimeoutError,
    ValidationError,
)
from pyclient.models import CategoryResponse, ProductResponse, UserResponse, parse_uuid


def _format_api_error(exc: APIError) -> str:
    """Format an APIError for terminal display without exposing sensitive data."""
    detail = exc.detail
    if isinstance(detail, dict) and "detail" in detail:
        detail_msg = str(detail["detail"])
    elif detail is not None:
        detail_msg = str(detail)
    else:
        detail_msg = str(exc)

    if isinstance(exc, AuthenticationError):
        return f"Authentication failed ({exc.status_code}): {detail_msg}"
    if isinstance(exc, AuthorizationError):
        return f"Permission denied ({exc.status_code}): {detail_msg}"
    if isinstance(exc, NotFoundError):
        return f"Not found ({exc.status_code}): {detail_msg}"
    if isinstance(exc, ConflictError):
        return f"Conflict ({exc.status_code}): {detail_msg}"
    if isinstance(exc, ValidationError):
        return f"Validation error ({exc.status_code}): {detail_msg}"
    if isinstance(exc, ServerError):
        return f"Server error ({exc.status_code}): {detail_msg}"
    return f"API error ({exc.status_code}): {detail_msg}"


def _format_error(exc: Exception) -> str:
    """Return a clean user-facing error message."""
    if isinstance(exc, APIError):
        return _format_api_error(exc)
    if isinstance(exc, PyClientTimeoutError):
        return f"Request timed out: {exc}"
    if isinstance(exc, NetworkError):
        return f"Connection error: {exc}"
    if isinstance(exc, PyClientError):
        return f"Client error: {exc}"
    return f"Invalid input: {exc}"


def _prompt_non_empty(
    prompt_text: str,
    *,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> str:
    while True:
        value = input_fn(prompt_text).strip()
        if value:
            return value
        print("Input cannot be empty.", file=output)


def _prompt_int(
    prompt_text: str,
    *,
    min_value: int = 0,
    max_value: Optional[int] = None,
    default: Optional[int] = None,
    allow_blank: bool = False,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> Optional[int]:
    while True:
        raw = input_fn(prompt_text).strip()
        if not raw:
            if default is not None:
                return default
            if allow_blank:
                return None
            print("Please enter a valid integer.", file=output)
            continue
        try:
            value = int(raw)
        except ValueError:
            print("Please enter a whole integer (no decimals or letters).", file=output)
            continue
        if value < min_value:
            print(f"Value must be >= {min_value}.", file=output)
            continue
        if max_value is not None and value > max_value:
            print(f"Value must be <= {max_value}.", file=output)
            continue
        return value


def _prompt_bool_optional(
    prompt_text: str,
    *,
    default: Optional[bool] = None,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> Optional[bool]:
    while True:
        raw = input_fn(prompt_text).strip().lower()
        if not raw:
            return default
        if raw in ("y", "yes", "true", "1"):
            return True
        if raw in ("n", "no", "false", "0"):
            return False
        print("Please enter 'y' or 'n' (or press Enter to skip).", file=output)


def _select_category(
    categories: list[CategoryResponse],
    *,
    allow_blank: bool = False,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> Optional[str]:
    if not categories:
        print("No categories exist on the backend.", file=output)
        return None

    print("\nAvailable Categories:", file=output)
    for idx, cat in enumerate(categories, start=1):
        print(f"  {idx}. {cat.name} ({cat.category_id})", file=output)

    while True:
        prompt = "Select category number" + (" (or press Enter to skip): " if allow_blank else ": ")
        raw = input_fn(prompt).strip()
        if not raw and allow_blank:
            return None
        try:
            choice = int(raw)
        except ValueError:
            # Also allow pasting a category UUID directly
            try:
                return str(parse_uuid(raw, "category_id"))
            except ValueError:
                print("Enter a valid category number or UUID.", file=output)
                continue
        if 1 <= choice <= len(categories):
            return str(categories[choice - 1].category_id)
        print(f"Choice must be between 1 and {len(categories)}.", file=output)


def _print_product(product: ProductResponse, output: TextIO) -> None:
    status = "active" if product.is_active else "inactive"
    print(
        f"- {product.name} | price_paise={product.price_paise} | status={status} "
        f"| product_id={product.product_id} | category_id={product.category_id}",
        file=output,
    )
    if product.description:
        print(f"  Description: {product.description}", file=output)


def _handle_create_product(
    client: ProductClient,
    *,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    categories = client.categories.list(skip=0, limit=200)
    if not categories:
        print("No categories found. Please create a category before creating a product.", file=output)
        return

    name = _prompt_non_empty("Product name: ", input_fn=input_fn, output=output)
    description = input_fn("Description (optional): ").strip()
    price_paise = _prompt_int(
        "Price in paise (positive integer): ",
        min_value=1,
        input_fn=input_fn,
        output=output,
    )
    assert price_paise is not None
    category_id = _select_category(categories, allow_blank=False, input_fn=input_fn, output=output)
    if category_id is None:
        return

    created = client.products.create(
        name=name,
        price_paise=price_paise,
        category_id=category_id,
        description=description,
    )
    print("\nProduct created successfully:", file=output)
    _print_product(created, output)


def _handle_modify_product(
    client: ProductClient,
    *,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    raw_id = _prompt_non_empty("Product ID (UUID) to modify: ", input_fn=input_fn, output=output)
    product_id = str(parse_uuid(raw_id, "product_id"))

    print("Leave a field blank to keep its current value.", file=output)
    raw_name = input_fn("New name: ").strip()
    name = raw_name if raw_name else None

    raw_desc = input_fn("New description: ").strip()
    description = raw_desc if raw_desc else None

    price_paise = _prompt_int(
        "New price in paise (positive integer): ",
        min_value=1,
        allow_blank=True,
        input_fn=input_fn,
        output=output,
    )

    category_id: Optional[str] = None
    change_cat = _prompt_bool_optional(
        "Change category? (y/N): ",
        default=False,
        input_fn=input_fn,
        output=output,
    )
    if change_cat:
        categories = client.categories.list(skip=0, limit=200)
        category_id = _select_category(categories, allow_blank=True, input_fn=input_fn, output=output)

    is_active = _prompt_bool_optional(
        "Active status (y/n, Enter to keep unchanged): ",
        default=None,
        input_fn=input_fn,
        output=output,
    )

    if all(v is None for v in (name, description, price_paise, category_id, is_active)):
        print("No fields were modified.", file=output)
        return

    updated = client.products.update(
        product_id,
        name=name,
        description=description,
        price_paise=price_paise,
        category_id=category_id,
        is_active=is_active,
    )
    print("\nProduct updated successfully:", file=output)
    _print_product(updated, output)


def _handle_delete_product(
    client: ProductClient,
    *,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    raw_id = _prompt_non_empty("Product ID (UUID) to delete: ", input_fn=input_fn, output=output)
    product_id = str(parse_uuid(raw_id, "product_id"))

    confirm = _prompt_bool_optional(
        f"Confirm delete product {product_id}? (y/N): ",
        default=False,
        input_fn=input_fn,
        output=output,
    )
    if not confirm:
        print("Delete cancelled.", file=output)
        return

    result = client.products.delete(product_id)
    print(f"Success: {result.message}", file=output)


def _handle_search_products(
    client: ProductClient,
    *,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    print("Leave filters blank to search all products.", file=output)
    raw_name = input_fn("Product name filter: ").strip()
    name = raw_name if raw_name else None

    category_id: Optional[str] = None
    filter_cat = _prompt_bool_optional(
        "Filter by category? (y/N): ",
        default=False,
        input_fn=input_fn,
        output=output,
    )
    if filter_cat:
        categories = client.categories.list(skip=0, limit=200)
        category_id = _select_category(categories, allow_blank=True, input_fn=input_fn, output=output)

    include_inactive = _prompt_bool_optional(
        "Include inactive products? (y/N): ",
        default=False,
        input_fn=input_fn,
        output=output,
    )
    skip = _prompt_int(
        "Skip (default 0): ",
        min_value=0,
        default=0,
        input_fn=input_fn,
        output=output,
    )
    limit = _prompt_int(
        "Limit (1-200, default 100): ",
        min_value=1,
        max_value=200,
        default=100,
        input_fn=input_fn,
        output=output,
    )
    assert include_inactive is not None and skip is not None and limit is not None

    products = client.products.list(
        name=name,
        category_id=category_id,
        include_inactive=include_inactive,
        skip=skip,
        limit=limit,
    )
    if not products:
        print("\nNo products found.", file=output)
        return

    print(f"\nFound {len(products)} product(s):", file=output)
    for prod in products:
        _print_product(prod, output)


def run_cli(
    *,
    input_fn: Callable[[str], str] = input,
    password_fn: Callable[[str], str] = getpass.getpass,
    output: TextIO = sys.stdout,
    client_factory: Callable[[str], ProductClient] = lambda url: ProductClient(base_url=url),
) -> int:
    """Run the interactive PyClient CLI session."""
    print("=== PyClient Product Management CLI ===", file=output)
    try:
        base_url = _prompt_non_empty(
            "Backend URL (e.g. https://api.example.com or http://127.0.0.1:8000): ",
            input_fn=input_fn,
            output=output,
        )
        username = _prompt_non_empty("Username: ", input_fn=input_fn, output=output)
        password = password_fn("Password: ")
        if not password:
            print("Password cannot be empty.", file=output)
            return 1
    except (EOFError, KeyboardInterrupt):
        print("\nExiting.", file=output)
        return 0

    try:
        with client_factory(base_url) as client:
            try:
                user: UserResponse = client.auth.login(username, password)
            except Exception as exc:
                print(_format_error(exc), file=output)
                return 1

            print(f"\nAuthenticated as '{user.username}' (role: {user.role}).", file=output)

            while True:
                if user.role == "admin":
                    print("\n--- Admin Menu ---", file=output)
                    print("1. Create Product", file=output)
                    print("2. Modify Product", file=output)
                    print("3. Delete Product", file=output)
                    print("4. Search Product", file=output)
                    print("5. Exit", file=output)
                    choice = input_fn("Select an option (1-5): ").strip()
                    action_map = {
                        "1": "create",
                        "2": "modify",
                        "3": "delete",
                        "4": "search",
                        "5": "exit",
                    }
                else:
                    print("\n--- User Menu ---", file=output)
                    print("1. Search Product", file=output)
                    print("2. Exit", file=output)
                    choice = input_fn("Select an option (1-2): ").strip()
                    action_map = {
                        "1": "search",
                        "2": "exit",
                    }

                action = action_map.get(choice)
                if action is None:
                    print("Invalid menu selection. Please try again.", file=output)
                    continue
                if action == "exit":
                    print("Goodbye.", file=output)
                    return 0

                try:
                    if action == "create":
                        _handle_create_product(client, input_fn=input_fn, output=output)
                    elif action == "modify":
                        _handle_modify_product(client, input_fn=input_fn, output=output)
                    elif action == "delete":
                        _handle_delete_product(client, input_fn=input_fn, output=output)
                    elif action == "search":
                        _handle_search_products(client, input_fn=input_fn, output=output)
                except Exception as exc:
                    print(_format_error(exc), file=output)
    except (EOFError, KeyboardInterrupt):
        print("\nGoodbye.", file=output)
        return 0
    except Exception as exc:
        print(_format_error(exc), file=output)
        return 1


def main() -> None:
    """Console script entry point."""
    raise SystemExit(run_cli())


if __name__ == "__main__":
    main()
