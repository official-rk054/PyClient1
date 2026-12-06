"""Live FastAPI backend integration tests (Stages A-F) aligned with openapi.json.

These tests are strictly separated from mocked unit tests and are skipped unless
`PYCLIENT_INTEGRATION_ENABLED=1`, `PYCLIENT_BASE_URL`, `PYCLIENT_TEST_USERNAME`,
`PYCLIENT_TEST_PASSWORD`, `PYCLIENT_ADMIN_USERNAME`, and `PYCLIENT_ADMIN_PASSWORD`
are configured for a non-production FastAPI environment.

Optional secondary user for Stage E cross-user order ownership verification:
`PYCLIENT_TEST_USER2_USERNAME` and `PYCLIENT_TEST_USER2_PASSWORD`.
"""

from __future__ import annotations

import os
from uuid import UUID, uuid4

import pytest

from pyclient import (
    AuthenticationError,
    AuthorizationError,
    NotFoundError,
    OrderItemCreate,
    ProductClient,
    ValidationError,
)

pytestmark = pytest.mark.integration


def _require_integration_env() -> tuple[str, str, str, str, str]:
    if os.getenv("PYCLIENT_INTEGRATION_ENABLED") != "1":
        pytest.skip(
            "Integration tests skipped: set PYCLIENT_INTEGRATION_ENABLED=1 and "
            "PYCLIENT_BASE_URL to run against a non-production FastAPI backend."
        )
    base_url = os.getenv("PYCLIENT_BASE_URL", "").strip()
    user_name = os.getenv("PYCLIENT_TEST_USERNAME", "").strip()
    user_pass = os.getenv("PYCLIENT_TEST_PASSWORD", "").strip()
    admin_name = os.getenv("PYCLIENT_ADMIN_USERNAME", "").strip()
    admin_pass = os.getenv("PYCLIENT_ADMIN_PASSWORD", "").strip()
    if not all([base_url, user_name, user_pass, admin_name, admin_pass]):
        pytest.skip(
            "Integration tests skipped: PYCLIENT_BASE_URL and test/admin "
            "username/password environment variables are required."
        )
    return base_url, user_name, user_pass, admin_name, admin_pass


def test_stage_a_and_b_connectivity_and_authentication() -> None:
    """Stage A (Connectivity) and Stage B (Authentication)."""
    base_url, user_name, user_pass, admin_name, admin_pass = _require_integration_env()

    with ProductClient(base_url=base_url) as client:
        # Stage A: Health & Readiness
        assert isinstance(client.health(), dict)
        assert isinstance(client.health_ready(), dict)

        # Stage B: Unauthenticated access & invalid credentials
        with pytest.raises(AuthenticationError):
            client.auth.me()

        with pytest.raises(AuthenticationError):
            client.auth.login(user_name, "invalid-password-attempt")
        assert not client.is_authenticated

        # User login via Basic Auth + /auth/me
        me = client.auth.login(user_name, user_pass)
        assert me.username == user_name
        assert me.role == "user"
        assert client.is_authenticated
        assert client.auth.me().username == user_name
        client.logout()
        assert not client.is_authenticated

        # Admin login via Basic Auth + /auth/me
        admin_me = client.auth.login(admin_name, admin_pass)
        assert admin_me.username == admin_name
        assert admin_me.role == "admin"
        client.logout()


def test_stage_c_d_e_permissions_catalog_orders_and_ownership() -> None:
    """Stages C (User), D (Admin), and E (Order Ownership) with safe cleanup."""
    base_url, user_name, user_pass, admin_name, admin_pass = _require_integration_env()
    suffix = uuid4().hex[:8]

    created_category_id: UUID | None = None
    created_product_id: UUID | None = None
    created_spec_id: UUID | None = None
    created_order_id: UUID | None = None

    with ProductClient(base_url=base_url) as admin_client:
        admin_client.auth.login(admin_name, admin_pass)
        try:
            # Stage D: Admin creates & manages category, product, specification
            cat = admin_client.categories.create(
                f"pyclient-cat-{suffix}", description="integration test category"
            )
            created_category_id = cat.category_id
            assert admin_client.categories.get(created_category_id).category_id == created_category_id
            admin_client.categories.update(created_category_id, description="updated")

            prod_name = f"pyclient-prod-{suffix}"
            prod = admin_client.products.create(
                name=prod_name,
                price_paise=2500,
                category_id=created_category_id,
                description="integration test product",
            )
            created_product_id = prod.product_id
            assert admin_client.products.get(created_product_id).product_id == created_product_id
            admin_client.products.update(created_product_id, price_paise=3000)

            # Duplicate product name rejected with HTTP 400
            with pytest.raises(ValidationError) as dup_exc:
                admin_client.products.create(
                    name=prod_name,
                    price_paise=2500,
                    category_id=created_category_id,
                    description="duplicate",
                )
            assert dup_exc.value.status_code == 400

            spec = admin_client.specifications.create_for_product(
                created_product_id, key="tier", value="test"
            )
            created_spec_id = spec.specification_id
            admin_client.specifications.update(created_spec_id, value="verified")

            # Stage C: Regular user browse + order creation + denied admin actions
            with ProductClient(base_url=base_url) as user_client:
                user_client.auth.login(user_name, user_pass)
                assert any(c.category_id == created_category_id for c in user_client.categories.list())
                assert any(p.product_id == created_product_id for p in user_client.products.list())
                assert any(
                    p.product_id == created_product_id
                    for p in user_client.products.list(name=prod_name)
                )
                assert any(
                    s.specification_id == created_spec_id
                    for s in user_client.specifications.list_for_product(created_product_id)
                )

                with pytest.raises(AuthorizationError):
                    user_client.categories.create(f"forbidden-{suffix}")
                with pytest.raises(AuthorizationError):
                    user_client.products.create(
                        name="forbidden", price_paise=100, category_id=created_category_id
                    )
                with pytest.raises(AuthorizationError):
                    user_client.products.delete(created_product_id)

                # Stage E: Order creation & ownership
                order = user_client.orders.create(
                    [OrderItemCreate(product_id=created_product_id, quantity=2)]
                )
                created_order_id = order.order_id
                assert order.total_amount_paise == 6000
                assert order.items[0].unit_price_paise == 3000
                assert user_client.orders.get(created_order_id).order_id == created_order_id
                assert any(o.order_id == created_order_id for o in user_client.orders.list())

            # Stage E (optional User B): cross-user order access denied
            user2_name = os.getenv("PYCLIENT_TEST_USER2_USERNAME", "").strip()
            user2_pass = os.getenv("PYCLIENT_TEST_USER2_PASSWORD", "").strip()
            if user2_name and user2_pass and created_order_id is not None:
                with ProductClient(base_url=base_url) as user2_client:
                    user2_client.auth.login(user2_name, user2_pass)
                    with pytest.raises(AuthorizationError):
                        user2_client.orders.get(created_order_id)

            # Stage D: Admin order management
            assert any(o.order_id == created_order_id for o in admin_client.orders.list())
            updated_order = admin_client.orders.update(created_order_id, status="confirmed")
            assert updated_order.status == "confirmed"
        finally:
            if created_order_id is not None:
                admin_client.orders.delete(created_order_id)
            if created_spec_id is not None:
                admin_client.specifications.delete(created_spec_id)
            if created_product_id is not None:
                admin_client.products.delete(created_product_id)
            if created_category_id is not None:
                admin_client.categories.delete(created_category_id)


def test_stage_f_resource_validation_and_not_found() -> None:
    """Stage F: Client-side OpenAPI validation and backend 404 handling."""
    base_url, user_name, user_pass, _, _ = _require_integration_env()
    missing_uuid = uuid4()

    with ProductClient(base_url=base_url) as client:
        client.auth.login(user_name, user_pass)

        with pytest.raises(ValueError):
            client.products.get("not-a-uuid")
        with pytest.raises(ValueError):
            client.orders.create([{"product_id": missing_uuid, "quantity": 0}])
        with pytest.raises(ValueError):
            client.products.create(name="x", price_paise=0, category_id=missing_uuid)
        with pytest.raises(ValueError):
            client.orders.update(missing_uuid, status="bad-status")  # type: ignore[arg-type]

        with pytest.raises(NotFoundError):
            client.products.get(missing_uuid)
