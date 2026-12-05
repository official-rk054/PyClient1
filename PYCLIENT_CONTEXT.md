# PyClient — Project Context

## Purpose
Build a reusable Python SDK for the Product Management System. PyClient communicates **only with the FastAPI backend over HTTP**. It must work unchanged when the backend switches between MongoDB, MySQL, and Neo4j.

## Ownership boundary
- This workspace is for the PyClient developer only.
- Do not implement database connections, database drivers, SQL, Cypher, MongoDB queries, FastAPI routes, or backend business logic here.
- Do not edit backend-owned files or redefine backend behavior.
- Treat the approved API contract below as the source of truth. If a required detail is missing or contradictory, stop and ask the developer/backend owner. Do not invent an endpoint, field, payload, status code, or permission.

## Agreed stack
- Windows 11
- Python 3.15.2 (verify interpreter availability and dependency compatibility before installation)
- HTTPX for HTTP communication
- python-dotenv for loading local configuration
- pytest and respx for tests

## API contract
Base URL: configured by the user; API prefix is `/api/v1`.

Authentication:
- `POST /auth/register` — public registration; registration must not allow self-assigned admin role.
- `POST /auth/login` — public login.
- `GET /auth/me` — authenticated current-user details.
- `POST /admin/users` — admin-only user creation.

Categories:
- `GET /categories` — authenticated.
- `POST /categories` — admin.
- `GET /categories/{id}` — authenticated.
- `PUT /categories/{id}` — admin.
- `DELETE /categories/{id}` — admin.

Products:
- `GET /products` — authenticated.
- `POST /products` — admin.
- `GET /products/{id}` — authenticated.
- `PUT /products/{id}` — admin.
- `DELETE /products/{id}` — admin.

Specifications:
- `GET /products/{id}/specifications` — authenticated.
- `POST /products/{id}/specifications` — admin.
- `PUT /specifications/{id}` — admin.
- `DELETE /specifications/{id}` — admin.

Orders:
- `POST /orders` — authenticated user/admin.
- `GET /orders` — authenticated; regular users receive only their own orders, admins may receive all orders according to backend authorization.
- `GET /orders/{id}` — owner or admin.
- `PUT /orders/{id}` — admin.
- `DELETE /orders/{id}` — admin.

HTTP method, path, and access rules above are agreed. Exact request/response schemas, pagination parameter names, error envelope, token response fields, and detailed status codes must be taken from the backend's approved OpenAPI schema or confirmed with its owner. Do not guess them.

## Cross-database invariants
- PyClient does not know which database is active.
- The same PyClient code and API contract must work with MongoDB, MySQL, and Neo4j backends.
- IDs are UUIDs.
- Monetary values are integer paise fields, not floating-point values.
- Orders are owned by the authenticated user; the client must not accept or send a caller-supplied `user_id` to create an order unless the backend contract explicitly requires it (current design says the server derives ownership from JWT).
- Order items contain product ID and quantity; server calculates/validates totals and snapshots purchase price.
- Users cannot access other users' orders. Backend authorization is authoritative; client-side checks are convenience only.

## Client design requirements
- Public entry point: `ProductClient(base_url=...)`.
- Resource interfaces: `client.auth`, `client.products`, `client.categories`, `client.specifications`, `client.orders`.
- `login()` stores the access token in memory and attaches `Authorization: Bearer <token>` to authenticated requests.
- Provide explicit logout/token clearing.
- Use configurable finite timeouts; do not disable TLS certificate verification.
- Use HTTPX connection management and provide `close()` plus context-manager support.
- Raise a small, documented exception hierarchy for transport failures and API error responses. Preserve HTTP status and safe response details.
- Never log passwords, access tokens, refresh tokens, or credential-bearing URLs.
- Do not silently retry non-idempotent operations such as POST order creation.
- Do not store credentials or tokens in source code. Do not persist tokens to disk by default.
- Keep API payloads and response models aligned with backend OpenAPI; avoid duplicating business rules in the SDK.

## Local configuration and secrets
- Local file: `.env` (developer-created; never commit).
- Template: `.env.example` (commit-safe placeholders only).
- Suggested variables: `PYCLIENT_BASE_URL`, `PYCLIENT_TIMEOUT`.
- Never put real credentials, API tokens, or production secrets in `.env.example`.
- Add `.env` to `.gitignore`. Do not create, print, or commit real credentials.

## Team coordination
Before changing any API-facing method or schema:
1. Check the backend OpenAPI document / approved schema.
2. If it differs from this contract, stop and report the exact discrepancy.
3. Ask the backend developer to approve contract changes.
4. Update client code and tests only after agreement.

## Definition of done
- Unit tests cover successful requests, authentication header behavior, error handling, timeouts, and no-token behavior.
- Tests use mocked HTTP; no real database connection is made by PyClient.
- A smoke test against the backend is optional and must use a non-production environment.
- No secrets in tracked files, logs, fixtures, screenshots, or test output.
