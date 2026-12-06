# Changelog

All notable changes to PyClient are documented in this file.

## [0.2.0] - 2026-12-07

### Changed
- Replaced JWT/Bearer authentication (`POST /auth/login`, `TokenResponse`) with HTTP Basic Authentication (`httpx.BasicAuth`) verified via `GET /api/v1/auth/me` (Variant A).
- Updated `openapi.json` to `HTTPBasic` security scheme, removed `/api/v1/auth/login`, added `name` query parameter to `GET /api/v1/products`, and documented HTTP `400` duplicate-product response (`{"detail": "Product already exists"}`).
- Extended `ProductsResource.list()` with optional `name` query parameter while preserving `category_id`, `include_inactive`, `skip`, and `limit`.

### Added
- Interactive CLI (`pyclient/cli.py`) and `pyclient` console script entry point in `pyproject.toml` with hidden password input (`getpass`), role-based menus (`admin` vs `user`), category selection, integer `price_paise` validation, and product CRUD/search.
- Unit tests in `tests/test_cli.py`, Basic Auth tests in `tests/test_auth_and_errors.py`, and product-name search / duplicate-product HTTP 400 tests in `tests/test_resources.py` and `tests/integration/test_live_backend.py`.

### Security
- Scrubbed `Basic <base64>` patterns in plain-text error fallbacks alongside `Bearer <token>`.
- Validated Basic Auth usernames against `:` and control characters.

## [0.1.0] - 2026-12-05

### Added
- Initial contract-independent SDK (`ProductClient`) with `auth`, `categories`, `products`, `specifications`, and `orders` resource interfaces over `httpx`.
- Environment configuration loader (`load_config`) using `python-dotenv` (`PYCLIENT_BASE_URL`, `PYCLIENT_TIMEOUT`).
- Exception hierarchy (`PyClientError`, `TransportError`, `TimeoutError`, `NetworkError`, `APIError`, `AuthenticationError`, `AuthorizationError`, `NotFoundError`, `ConflictError`, `ValidationError`, `ServerError`).
- Typed request/response models (`OrderCreate`, `OrderStatusUpdate`, `OrderItemCreate`, `UserResponse`, `TokenResponse`, `CategoryResponse`, `ProductResponse`, `SpecificationResponse`, `OrderResponse`, `MessageResponse`) with strict runtime type validation (`_require_bool`, `_require_int`, `_require_str`, `_require_list`, `parse_uuid`).
- `ProductClient.health()` and `ProductClient.health_ready()` for `/api/v1/health` and `/api/v1/health/ready`.
- Staged live integration suite (Stages A–F) in `tests/integration/test_live_backend.py`.
- Documentation: `README.md`, `SECURITY.md`, `DEPLOYMENT.md`, `CHANGELOG.md`.

### Security
- Validated `base_url` with `urlparse`, rejecting embedded credentials, query strings, fragments, and invalid schemes.
- Rejected `bool`, non-finite, and non-positive values for `timeout`.
- Explicitly disabled HTTP redirects (`follow_redirects=False`) and raised `APIError` on 3xx responses.
- Enforced TLS verification (`verify=True`) and zero automatic retries (`retries=0`).
- Cleared in-memory tokens on `logout()` and `close()`, and blocked post-close requests with `TransportError`.
- Added CRLF/null-byte validation in `set_token()` and path-traversal/control-character validation in `_format_resource_id()`.
- Expanded error redaction to `+json` media types, additional sensitive keys, and `Bearer <token>` scrubbing in text responses; detached `httpx.Request` from `TimeoutError`/`NetworkError` via `from None`.
- Rejected recursive `user_id` keys in `OrdersResource.create()` and required non-empty `payload` or `data` in `AuthResource.login()`.
