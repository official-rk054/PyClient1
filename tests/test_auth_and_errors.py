"""Unit tests for authentication, bearer headers, error handling, and timeouts."""

from __future__ import annotations

import json
import ssl

import httpx
import pytest
import respx

from pyclient import (
    APIError,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NetworkError,
    NotFoundError,
    ProductClient,
    ServerError,
    TimeoutError as PyClientTimeoutError,
    TokenResponse,
    TransportError,
    UserResponse,
    ValidationError,
)

BASE_URL = "http://127.0.0.1:8000/api/v1"
USER_UUID = "11111111-2222-3333-4444-555555555555"
NOW_ISO = "2026-12-05T10:00:00Z"


def _user_payload(role: str = "user") -> dict[str, object]:
    return {
        "user_id": USER_UUID,
        "username": "alice",
        "role": role,
        "created_at": NOW_ISO,
        "updated_at": NOW_ISO,
    }


def test_login_stores_token_and_attaches_bearer_header() -> None:
    with respx.mock(base_url=BASE_URL, assert_all_called=True) as mock:
        login_route = mock.post("/auth/login").mock(
            return_value=httpx.Response(
                200,
                json={
                    "access_token": "secret-jwt-123",
                    "token_type": "bearer",
                    "expires_in": 3600,
                    "user": _user_payload(),
                },
            )
        )
        me_route = mock.get("/auth/me").mock(
            return_value=httpx.Response(200, json=_user_payload())
        )

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            assert not client.is_authenticated
            result = client.auth.login("alice", "password123")
            assert isinstance(result, TokenResponse)
            assert result.access_token == "secret-jwt-123"
            assert result.expires_in == 3600
            assert result.user.username == "alice"
            assert client.is_authenticated
            assert "secret-jwt-123" not in repr(client)

            me = client.auth.me()
            assert isinstance(me, UserResponse)
            assert str(me.user_id) == USER_UUID

        assert login_route.called
        assert json.loads(login_route.calls[0].request.content) == {
            "username": "alice",
            "password": "password123",
        }
        assert "Authorization" not in login_route.calls[0].request.headers
        assert me_route.calls[0].request.headers["Authorization"] == "Bearer secret-jwt-123"


def test_public_routes_never_attach_existing_token() -> None:
    with respx.mock(base_url=BASE_URL, assert_all_called=True) as mock:
        reg_route = mock.post("/auth/register").mock(
            return_value=httpx.Response(201, json=_user_payload())
        )
        login_route = mock.post("/auth/login").mock(
            return_value=httpx.Response(
                200,
                json={
                    "access_token": "new-tok",
                    "token_type": "bearer",
                    "expires_in": 3600,
                    "user": _user_payload(),
                },
            )
        )
        health_route = mock.get("/health").mock(
            return_value=httpx.Response(200, json={"status": "ok"})
        )

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            client.set_token("existing-token-should-not-leak")
            user = client.auth.register("alice", "password123")
            assert isinstance(user, UserResponse)
            assert client.health() == {"status": "ok"}
            client.auth.login("alice", "password123")

        assert "Authorization" not in reg_route.calls[0].request.headers
        assert "Authorization" not in health_route.calls[0].request.headers
        assert "Authorization" not in login_route.calls[0].request.headers


def test_register_and_login_validation() -> None:
    with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
        with pytest.raises(ValueError):
            client.auth.register("ab", "password123")
        with pytest.raises(ValueError):
            client.auth.register("alice", "short")
        with pytest.raises(ValueError):
            client.auth.login("", "password123")
        with pytest.raises(ValueError):
            client.auth.login("alice", "")


def test_logout_clears_token() -> None:
    with respx.mock(base_url=BASE_URL, assert_all_called=True) as mock:
        me_route = mock.get("/auth/me").mock(
            return_value=httpx.Response(200, json=_user_payload())
        )

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            client.set_token("tok-1")
            assert client.is_authenticated
            client.auth.logout()
            assert not client.is_authenticated

            client.auth.me()

        assert "Authorization" not in me_route.calls[0].request.headers


@pytest.mark.parametrize(
    ("status_code", "expected_exc"),
    [
        (400, ValidationError),
        (401, AuthenticationError),
        (403, AuthorizationError),
        (404, NotFoundError),
        (409, ConflictError),
        (422, ValidationError),
        (500, ServerError),
    ],
)
def test_api_errors_map_without_leaking_secrets(
    status_code: int,
    expected_exc: type[Exception],
) -> None:
    with respx.mock(base_url=BASE_URL, assert_all_called=True) as mock:
        mock.get("/products").mock(
            return_value=httpx.Response(
                status_code,
                json={
                    "detail": "denied",
                    "password": "raw-password",
                    "access_token": "raw-token",
                },
            )
        )

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            client.set_token("bearer-secret-xyz")
            with pytest.raises(expected_exc) as exc_info:
                client.products.list()

        err = exc_info.value
        assert "bearer-secret-xyz" not in str(err)
        assert err.status_code == status_code  # type: ignore[attr-defined]
        assert err.detail["password"] == "[REDACTED]"  # type: ignore[attr-defined]
        assert err.detail["access_token"] == "[REDACTED]"  # type: ignore[attr-defined]


def test_timeout_raises_pyclient_timeout_error() -> None:
    with respx.mock(base_url=BASE_URL, assert_all_called=True) as mock:
        mock.get("/products").mock(side_effect=httpx.ReadTimeout("timed out"))

        with ProductClient(base_url=BASE_URL, timeout=2.0) as client:
            with pytest.raises(PyClientTimeoutError):
                client.products.list()


def test_network_error_raises_pyclient_network_error() -> None:
    with respx.mock(base_url=BASE_URL, assert_all_called=True) as mock:
        mock.get("/products").mock(side_effect=httpx.ConnectError("connection refused"))

        with ProductClient(base_url=BASE_URL, timeout=2.0) as client:
            client.set_token("secret-header-tok")
            with pytest.raises(NetworkError) as exc_info:
                client.products.list()

        assert exc_info.value.__cause__ is None


def test_redirects_are_not_followed() -> None:
    with respx.mock(base_url=BASE_URL, assert_all_called=True) as mock:
        redirect_route = mock.get("/products").mock(
            return_value=httpx.Response(
                302,
                headers={"Location": "https://evil.example.com/steal"},
            )
        )

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            client.set_token("bearer-tok")
            with pytest.raises(APIError) as exc_info:
                client.products.list()

        assert exc_info.value.status_code == 302
        assert redirect_route.call_count == 1


def test_error_sanitization_problem_json_and_text_bearer() -> None:
    with respx.mock(base_url=BASE_URL, assert_all_called=True) as mock:
        mock.get("/products").mock(
            return_value=httpx.Response(
                400,
                headers={"content-type": "application/problem+json; charset=utf-8"},
                json={"title": "bad", "api_key": "k-123", "jwt": "j-123"},
            )
        )
        mock.get("/categories").mock(
            return_value=httpx.Response(
                502,
                headers={"content-type": "text/plain"},
                text="upstream failed with Bearer secret.jwt.token",
            )
        )

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            with pytest.raises(ValidationError) as err1:
                client.products.list()
            assert err1.value.detail["api_key"] == "[REDACTED]"
            assert err1.value.detail["jwt"] == "[REDACTED]"

            with pytest.raises(ServerError) as err2:
                client.categories.list()
            assert "secret.jwt.token" not in str(err2.value.detail)
            assert "Bearer [REDACTED]" in str(err2.value.detail)


def test_close_clears_token_and_blocks_subsequent_requests() -> None:
    client = ProductClient(base_url=BASE_URL, timeout=5.0)
    with client:
        client.set_token("tok-before-close")
        assert client.is_authenticated

    assert not client.is_authenticated
    with pytest.raises(TransportError):
        client.products.list()


def test_set_token_validation_and_bearer_prefix_stripping() -> None:
    with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
        with pytest.raises(ValueError):
            client.set_token("bad\r\ntoken")
        with pytest.raises(ValueError):
            client.set_token("Bearer   ")

        client.set_token("Bearer clean-jwt")
        assert client._transport._access_token == "clean-jwt"  # noqa: SLF001


def test_tls_verification_enabled_by_default() -> None:
    with ProductClient(base_url="https://api.example.com", timeout=5.0) as client:
        ssl_ctx = client._transport._client._transport._pool._ssl_context  # noqa: SLF001
        assert isinstance(ssl_ctx, ssl.SSLContext)
        assert ssl_ctx.verify_mode == ssl.CERT_REQUIRED


def test_malformed_auth_responses_rejected() -> None:
    with respx.mock(base_url=BASE_URL, assert_all_called=True) as mock:
        mock.post("/auth/login").mock(
            return_value=httpx.Response(
                200,
                json={
                    "access_token": "tok",
                    "token_type": "mac",
                    "expires_in": 3600,
                    "user": _user_payload(),
                },
            )
        )
        mock.get("/auth/me").mock(
            return_value=httpx.Response(200, json=_user_payload(role="superadmin"))
        )

        with ProductClient(base_url=BASE_URL, timeout=5.0) as client:
            with pytest.raises(ValueError, match="token_type"):
                client.auth.login("alice", "password123")
            with pytest.raises(ValueError, match="role"):
                client.auth.me()
