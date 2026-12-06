"""Authentication resource interface (`/auth/*` and `/admin/users`)."""

from __future__ import annotations

from pyclient.models import VALID_USER_ROLES, UserResponse, UserRole
from pyclient.resources.base import BaseResource


class AuthResource(BaseResource):
    """Client interface for authentication and user endpoints."""

    def register(self, username: str, password: str) -> UserResponse:
        """Register a new user via `POST /auth/register` (public).

        Server-side authorization is authoritative and rejects self-assigned
        admin roles under the approved API contract.
        """
        if not (3 <= len(username) <= 64):
            raise ValueError("username must be between 3 and 64 characters.")
        if not (8 <= len(password) <= 128):
            raise ValueError("password must be between 8 and 128 characters.")

        data = self._transport.request(
            "POST",
            "/auth/register",
            auth_required=False,
            json={"username": username, "password": password},
        )
        return UserResponse.from_dict(data)

    def login(self, username: str, password: str) -> UserResponse:
        """Configure HTTP Basic Auth and verify credentials via `GET /auth/me`.

        Clears configured credentials if verification fails.
        """
        if not (1 <= len(username) <= 64):
            raise ValueError("username must be between 1 and 64 characters.")
        if not (1 <= len(password) <= 128):
            raise ValueError("password must be between 1 and 128 characters.")

        self._transport.set_basic_auth(username, password)
        try:
            return self.me()
        except Exception:
            self._transport.clear_auth()
            raise

    def me(self) -> UserResponse:
        """Fetch current authenticated user details via `GET /auth/me`."""
        data = self._transport.request("GET", "/auth/me", auth_required=True)
        return UserResponse.from_dict(data)

    def create_admin_user(
        self,
        username: str,
        password: str,
        *,
        role: UserRole = "user",
    ) -> UserResponse:
        """Create a user as an admin via `POST /admin/users`."""
        if not (3 <= len(username) <= 64):
            raise ValueError("username must be between 3 and 64 characters.")
        if not (8 <= len(password) <= 128):
            raise ValueError("password must be between 8 and 128 characters.")
        if role not in VALID_USER_ROLES:
            raise ValueError("role must be 'user' or 'admin'.")

        data = self._transport.request(
            "POST",
            "/admin/users",
            auth_required=True,
            json={"username": username, "password": password, "role": role},
        )
        return UserResponse.from_dict(data)

    def logout(self) -> None:
        """Clear in-memory Basic Auth credentials."""
        self._transport.clear_auth()
