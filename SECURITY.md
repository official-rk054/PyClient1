# Security Policy — PyClient

## Secret Management
- Never hardcode passwords, API keys, JWTs, or bearer tokens in source code, tests, or documentation.
- Store local settings in `.env` (git-ignored) and keep `.env.example` limited to safe placeholders.
- `ClientConfig` rejects `base_url` values containing embedded credentials (`https://user:pass@host`).

## HTTPS and Transport Security
- TLS certificate verification (`verify=True`) is always enabled on `httpx.Client` and must never be disabled.
- Use `https://` for all hosted, staging, and production environments. HTTP Basic Authentication only Base64-encodes credentials (it does not encrypt them), so never describe it as secure over plain `http://`. Plain `http://` is for local development (`127.0.0.1` / `localhost`) only.
- HTTP redirects are explicitly disabled (`follow_redirects=False`), and 3xx responses raise `APIError` rather than forwarding `Authorization` headers to another host.
- Finite positive timeouts are mandatory; `bool`, `0`, negative, `inf`, and `nan` values are rejected.
- Automatic retries are disabled (`retries=0`) to prevent duplicate non-idempotent operations such as `POST /orders`.

## Credential Handling (HTTP Basic Auth)
- Basic Auth credentials (`httpx.BasicAuth`) are stored in memory only (`HttpTransport._basic_auth`) and are never written to disk.
- `set_basic_auth()` rejects `:` and control characters (`\r`, `\n`, `\x00`) in usernames/passwords to prevent header injection.
- Public endpoints (`POST /auth/register`, `GET /health`, `GET /health/ready`) run with `auth_required=False` so configured credentials are never attached.
- `logout()` and `close()` (including exiting `with ProductClient(...)`) clear in-memory credentials.
- Post-close requests raise `TransportError` rather than continuing on a closed client.

## Error Sanitization & Safe Logging
- JSON and `+json` (e.g. `application/problem+json`) error details recursively redact sensitive keys (`password`, `access_token`, `refresh_token`, `token`, `authorization`, `secret`, `client_secret`, `api_key`, `x-api-key`, `cookie`, `set-cookie`, `jwt`, `bearer`).
- Plain-text error fallbacks scrub `Basic <base64>` and `Bearer <token>` patterns and truncate output.
- Transport exceptions (`TimeoutError`, `NetworkError`) are raised `from None` so `httpx.Request` objects containing `Authorization` headers are not retained on `__cause__`.
- Host applications enabling `httpx`/`httpcore` `DEBUG` logging must filter `Authorization` headers in their logging configuration.

## Authorization Responsibilities
- Server-side authorization is authoritative. PyClient does not enforce RBAC locally.
- `OrdersResource.create()` rejects caller-supplied `user_id` (including nested mappings) because order ownership is derived from the authenticated user on the backend.

## Reporting a Vulnerability
Do not open public issues with live tokens or reproducible exploit payloads against production. Report security issues privately to the project maintainers with reproduction steps against a local or mocked environment.
