# Security Policy — PyClient

## Secret Management
- Never hardcode passwords, API keys, JWTs, or bearer tokens in source code, tests, or documentation.
- Store local settings in `.env` (git-ignored) and keep `.env.example` limited to safe placeholders.
- `ClientConfig` rejects `base_url` values containing embedded credentials (`https://user:pass@host`).

## HTTPS and Transport Security
- TLS certificate verification (`verify=True`) is always enabled on `httpx.Client` and must never be disabled.
- Use `https://` for all hosted, staging, and production environments. Plain `http://` is for local development (`127.0.0.1` / `localhost`) only.
- HTTP redirects are explicitly disabled (`follow_redirects=False`), and 3xx responses raise `APIError` rather than forwarding `Authorization` headers to another host.
- Finite positive timeouts are mandatory; `bool`, `0`, negative, `inf`, and `nan` values are rejected.
- Automatic retries are disabled (`retries=0`) to prevent duplicate non-idempotent operations such as `POST /orders`.

## Token Handling
- Access tokens are stored in memory only (`HttpTransport._access_token`) and are never written to disk by default.
- `set_token()` rejects control characters (`\r`, `\n`, `\x00`) to prevent HTTP header injection.
- Public endpoints (`POST /auth/register`, `POST /auth/login`) run with `auth_required=False` so an existing token is never attached.
- `logout()` and `close()` (including exiting `with ProductClient(...)`) clear the in-memory token.
- Post-close requests raise `TransportError` rather than continuing on a closed client.

## Error Sanitization & Safe Logging
- JSON and `+json` (e.g. `application/problem+json`) error details recursively redact sensitive keys (`password`, `access_token`, `refresh_token`, `token`, `authorization`, `secret`, `client_secret`, `api_key`, `x-api-key`, `cookie`, `set-cookie`, `jwt`, `bearer`).
- Plain-text error fallbacks scrub `Bearer <token>` patterns and truncate output.
- Transport exceptions (`TimeoutError`, `NetworkError`) are raised `from None` so `httpx.Request` objects containing `Authorization` headers are not retained on `__cause__`.
- Host applications enabling `httpx`/`httpcore` `DEBUG` logging must filter `Authorization` headers in their logging configuration.

## Authorization Responsibilities
- Server-side authorization is authoritative. PyClient does not enforce RBAC locally.
- `OrdersResource.create()` rejects caller-supplied `user_id` (including nested mappings) because order ownership is derived from the authenticated JWT on the backend.

## Reporting a Vulnerability
Do not open public issues with live tokens or reproducible exploit payloads against production. Report security issues privately to the project maintainers with reproduction steps against a local or mocked environment.
