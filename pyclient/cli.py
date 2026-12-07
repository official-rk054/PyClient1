"""Interactive command-line interface for PyClient."""

from __future__ import annotations

import getpass
from typing import Callable, Optional, TextIO, cast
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
from pyclient.models import (
    VALID_ORDER_STATUSES,
    CategoryResponse,
    OrderItemCreate,
    OrderResponse,
    OrderStatus,
    ProductResponse,
    SpecificationResponse,
    UserResponse,
    parse_uuid,
)

PREDEFINED_SPEC_KEYS: tuple[str, ...] = (
    "Brand",
    "Model",
    "Color",
    "Material",
    "Dimensions",
    "Weight",
    "Warranty",
)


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


def _fill_predefined_specs_form(
    client: ProductClient,
    product_id: str,
    *,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> list[SpecificationResponse]:
    print("\n--- Product Specifications Form (leave blank to skip) ---", file=output)
    created_specs: list[SpecificationResponse] = []
    for key in PREDEFINED_SPEC_KEYS:
        val = input_fn(f"{key}: ").strip()
        if val:
            spec = client.specifications.create_for_product(
                product_id,
                key=key,
                value=val,
            )
            created_specs.append(spec)

    add_custom = _prompt_bool_optional(
        "Add a custom specification? (y/N): ",
        default=False,
        input_fn=input_fn,
        output=output,
    )
    while add_custom:
        key = _prompt_non_empty("Specification key: ", input_fn=input_fn, output=output)
        value = _prompt_non_empty("Specification value: ", input_fn=input_fn, output=output)
        spec = client.specifications.create_for_product(
            product_id,
            key=key,
            value=value,
        )
        created_specs.append(spec)
        add_custom = _prompt_bool_optional(
            "Add another custom specification? (y/N): ",
            default=False,
            input_fn=input_fn,
            output=output,
        )

    if not created_specs:
        print("No specifications added.", file=output)
    else:
        print(f"\nSaved {len(created_specs)} specification(s).", file=output)
        for spec in created_specs:
            print(
                f"  - {spec.key}: {spec.value} (specification_id={spec.specification_id})",
                file=output,
            )
    return created_specs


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
    )
    print("\nProduct created successfully:", file=output)
    _print_product(created, output)
    _fill_predefined_specs_form(
        client,
        str(created.product_id),
        input_fn=input_fn,
        output=output,
    )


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

    if all(v is None for v in (name, price_paise, category_id, is_active)):
        print("No fields were modified.", file=output)
        return

    updated = client.products.update(
        product_id,
        name=name,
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


def _print_order(order: OrderResponse, output: TextIO) -> None:
    print(
        f"- order_id={order.order_id} | status={order.status} "
        f"| total_amount_paise={order.total_amount_paise} | created_at={order.created_at} "
        f"| user_id={order.user_id}",
        file=output,
    )
    for item in order.items:
        print(
            f"  - product_id={item.product_id} | quantity={item.quantity} "
            f"| unit_price_paise={item.unit_price_paise}",
            file=output,
        )


def _handle_order_products(
    client: ProductClient,
    *,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    products = client.products.list(include_inactive=False, skip=0, limit=100)
    if not products:
        print("No active products available to order.", file=output)
        return

    print("\nActive Products:", file=output)
    for idx, prod in enumerate(products, start=1):
        print(
            f"  {idx}. {prod.name} (product_id={prod.product_id}, price_paise={prod.price_paise})",
            file=output,
        )

    items: list[OrderItemCreate] = []
    while len(items) < 100:
        while True:
            raw = input_fn("Select product number or UUID: ").strip()
            try:
                choice = int(raw)
            except ValueError:
                try:
                    product_id = str(parse_uuid(raw, "product_id"))
                    break
                except ValueError:
                    print("Enter a valid product number or UUID.", file=output)
                    continue
            if 1 <= choice <= len(products):
                product_id = str(products[choice - 1].product_id)
                break
            print(f"Choice must be between 1 and {len(products)}.", file=output)

        quantity = _prompt_int(
            "Quantity (1-1000): ",
            min_value=1,
            max_value=1000,
            input_fn=input_fn,
            output=output,
        )
        assert quantity is not None
        items.append(OrderItemCreate(product_id=product_id, quantity=quantity))

        if len(items) >= 100:
            print("Maximum of 100 items per order reached.", file=output)
            break

        add_more = _prompt_bool_optional(
            "Add another item? (y/N): ",
            default=False,
            input_fn=input_fn,
            output=output,
        )
        if not add_more:
            break

    order = client.orders.create(items)
    print("\nOrder placed successfully:", file=output)
    _print_order(order, output)


def _handle_view_orders(
    client: ProductClient,
    *,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    status: Optional[OrderStatus] = None
    while True:
        raw_status = (
            input_fn(
                "Status filter (pending, confirmed, shipped, delivered, cancelled; blank for all): "
            )
            .strip()
            .lower()
        )
        if not raw_status:
            break
        if raw_status in VALID_ORDER_STATUSES:
            status = cast(OrderStatus, raw_status)
            break
        print(
            f"Invalid status. Must be one of: {', '.join(sorted(VALID_ORDER_STATUSES))}.",
            file=output,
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
    assert skip is not None and limit is not None

    orders = client.orders.list(status=status, skip=skip, limit=limit)
    if not orders:
        print("\nNo orders found.", file=output)
        return

    print(f"\nFound {len(orders)} order(s):", file=output)
    for order in orders:
        _print_order(order, output)


def _handle_manage_orders(
    client: ProductClient,
    *,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    while True:
        print("\n--- Manage Orders ---", file=output)
        print("1. List Orders", file=output)
        print("2. View Order by ID", file=output)
        print("3. Update Order Status", file=output)
        print("4. Delete Order", file=output)
        print("5. Back", file=output)
        choice = input_fn("Select an option (1-5): ").strip()

        if choice == "5":
            return
        if choice not in ("1", "2", "3", "4"):
            print("Invalid menu selection. Please try again.", file=output)
            continue

        try:
            if choice == "1":
                _handle_view_orders(client, input_fn=input_fn, output=output)
            elif choice == "2":
                raw_id = _prompt_non_empty(
                    "Order ID (UUID): ",
                    input_fn=input_fn,
                    output=output,
                )
                order_id = str(parse_uuid(raw_id, "order_id"))
                order = client.orders.get(order_id)
                print("\nOrder details:", file=output)
                _print_order(order, output)
            elif choice == "3":
                raw_id = _prompt_non_empty(
                    "Order ID (UUID) to update: ",
                    input_fn=input_fn,
                    output=output,
                )
                order_id = str(parse_uuid(raw_id, "order_id"))
                while True:
                    raw_status = (
                        input_fn(
                            "New status (pending, confirmed, shipped, delivered, cancelled): "
                        )
                        .strip()
                        .lower()
                    )
                    if raw_status in VALID_ORDER_STATUSES:
                        status = cast(OrderStatus, raw_status)
                        break
                    print(
                        f"Invalid status. Must be one of: {', '.join(sorted(VALID_ORDER_STATUSES))}.",
                        file=output,
                    )
                updated = client.orders.update(order_id, status=status)
                print("\nOrder updated successfully:", file=output)
                _print_order(updated, output)
            elif choice == "4":
                raw_id = _prompt_non_empty(
                    "Order ID (UUID) to delete: ",
                    input_fn=input_fn,
                    output=output,
                )
                order_id = str(parse_uuid(raw_id, "order_id"))
                confirm = _prompt_bool_optional(
                    f"Confirm delete order {order_id}? (y/N): ",
                    default=False,
                    input_fn=input_fn,
                    output=output,
                )
                if not confirm:
                    print("Delete cancelled.", file=output)
                else:
                    result = client.orders.delete(order_id)
                    print(f"Success: {result.message}", file=output)
        except (EOFError, KeyboardInterrupt):
            raise
        except Exception as exc:
            print(_format_error(exc), file=output)


def _handle_manage_specifications(
    client: ProductClient,
    *,
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    raw_id = _prompt_non_empty("Product ID (UUID): ", input_fn=input_fn, output=output)
    product_id = str(parse_uuid(raw_id, "product_id"))

    while True:
        print("\n--- Manage Specifications ---", file=output)
        print("1. List Specifications", file=output)
        print("2. Fill Predefined Specs Form", file=output)
        print("3. Add Custom Specification", file=output)
        print("4. Update Specification", file=output)
        print("5. Delete Specification", file=output)
        print("6. Back", file=output)
        choice = input_fn("Select an option (1-6): ").strip()

        if choice == "6":
            return
        if choice not in ("1", "2", "3", "4", "5"):
            print("Invalid menu selection. Please try again.", file=output)
            continue

        try:
            if choice == "1":
                specs = client.specifications.list_for_product(product_id)
                if not specs:
                    print("\nNo specifications found.", file=output)
                else:
                    print(f"\nFound {len(specs)} specification(s):", file=output)
                    for spec in specs:
                        print(
                            f"- {spec.key}: {spec.value} | specification_id={spec.specification_id}",
                            file=output,
                        )
            elif choice == "2":
                _fill_predefined_specs_form(
                    client,
                    product_id,
                    input_fn=input_fn,
                    output=output,
                )
            elif choice == "3":
                key = _prompt_non_empty("Specification key: ", input_fn=input_fn, output=output)
                value = _prompt_non_empty("Specification value: ", input_fn=input_fn, output=output)
                spec = client.specifications.create_for_product(
                    product_id,
                    key=key,
                    value=value,
                )
                print("\nSpecification added:", file=output)
                print(
                    f"- {spec.key}: {spec.value} | specification_id={spec.specification_id}",
                    file=output,
                )
            elif choice == "4":
                raw_spec_id = _prompt_non_empty(
                    "Specification ID (UUID) to update: ",
                    input_fn=input_fn,
                    output=output,
                )
                spec_id = str(parse_uuid(raw_spec_id, "specification_id"))
                print("Leave a field blank to keep its current value.", file=output)
                raw_key = input_fn("New key: ").strip()
                key = raw_key if raw_key else None
                raw_val = input_fn("New value: ").strip()
                value = raw_val if raw_val else None
                if key is None and value is None:
                    print("No fields were modified.", file=output)
                else:
                    updated = client.specifications.update(spec_id, key=key, value=value)
                    print("\nSpecification updated:", file=output)
                    print(
                        f"- {updated.key}: {updated.value} | specification_id={updated.specification_id}",
                        file=output,
                    )
            elif choice == "5":
                raw_spec_id = _prompt_non_empty(
                    "Specification ID (UUID) to delete: ",
                    input_fn=input_fn,
                    output=output,
                )
                spec_id = str(parse_uuid(raw_spec_id, "specification_id"))
                confirm = _prompt_bool_optional(
                    f"Confirm delete specification {spec_id}? (y/N): ",
                    default=False,
                    input_fn=input_fn,
                    output=output,
                )
                if not confirm:
                    print("Delete cancelled.", file=output)
                else:
                    result = client.specifications.delete(spec_id)
                    print(f"Success: {result.message}", file=output)
        except (EOFError, KeyboardInterrupt):
            raise
        except Exception as exc:
            print(_format_error(exc), file=output)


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
                    print("5. Manage Orders", file=output)
                    print("6. Manage Specifications", file=output)
                    print("7. Exit", file=output)
                    choice = input_fn("Select an option (1-7): ").strip()
                    action_map = {
                        "1": "create",
                        "2": "modify",
                        "3": "delete",
                        "4": "search",
                        "5": "manage_orders",
                        "6": "manage_specs",
                        "7": "exit",
                    }
                else:
                    print("\n--- User Menu ---", file=output)
                    print("1. Search Product", file=output)
                    print("2. Order Products", file=output)
                    print("3. My Orders", file=output)
                    print("4. Exit", file=output)
                    choice = input_fn("Select an option (1-4): ").strip()
                    action_map = {
                        "1": "search",
                        "2": "order",
                        "3": "orders",
                        "4": "exit",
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
                    elif action == "order":
                        _handle_order_products(client, input_fn=input_fn, output=output)
                    elif action == "orders":
                        _handle_view_orders(client, input_fn=input_fn, output=output)
                    elif action == "manage_orders":
                        _handle_manage_orders(client, input_fn=input_fn, output=output)
                    elif action == "manage_specs":
                        _handle_manage_specifications(client, input_fn=input_fn, output=output)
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
