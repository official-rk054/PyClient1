# Antigravity Agent Instructions — PyClient

You are working only on the PyClient SDK in `C:\Users\ATHIKA\Desktop\PyClient1`.

Read `PYCLIENT_CONTEXT.md` before doing anything. The approved API contract in that file is authoritative.

## First action: inspect, do not modify
1. Inspect the existing folder, Git status, Python interpreter, and existing files.
2. Do not overwrite, delete, rename, or reformat existing files without explaining the impact and getting approval.
3. Report the current structure and any conflicts with the context document.
4. Check whether Python 3.15.2 is actually available. Check package support before installing.
5. Do not access, modify, or generate backend-owned code.

## Scope
Implement a database-independent Python SDK that calls FastAPI exclusively through HTTP using HTTPX. The SDK must work unchanged against whichever database the backend selects.

Implement these resource interfaces:
- `ProductClient`
- `client.auth`
- `client.products`
- `client.categories`
- `client.specifications`
- `client.orders`

Use the exact approved routes in `PYCLIENT_CONTEXT.md`. Do not invent request/response fields, pagination names, error formats, token field names, or status-code behavior. Obtain exact schemas from the backend OpenAPI document or ask the developer to provide them. If unavailable, implement only contract-independent scaffolding and clearly list blocked items.

## Required engineering behavior
- Use type hints, focused modules, readable docstrings, and small methods.
- Use HTTPX with finite configurable timeouts, TLS verification enabled, and proper client cleanup/context-manager support.
- Keep access tokens in memory only by default. Attach bearer tokens only to authenticated requests. Provide logout/token clearing.
- Never log or expose passwords, tokens, secrets, or sensitive request headers.
- Never hardcode credentials. Load local settings from `.env` using python-dotenv; provide `.env.example` with placeholders only.
- Ensure `.env`, virtual environments, caches, and local secrets are ignored by Git.
- Do not add database drivers or database-specific code.
- Do not duplicate backend authorization/business logic. Server-side authorization is authoritative.
- Do not automatically retry order-creation POST requests.
- Do not send a client-supplied `user_id` when placing an order; ownership is assigned by the server under the agreed contract.
- Do not weaken TLS verification or use insecure defaults.
- Keep dependencies minimal. Do not add a dependency without explaining why.

## Testing
Use pytest and respx to mock HTTP calls. Test:
- URL construction and HTTP methods.
- Successful response parsing based on confirmed schemas.
- Login and bearer-token attachment.
- Logout/token clearing.
- 401/403 and other API errors without leaking secrets.
- Timeout and network failures.
- No token attached to public login/register calls.
- Order creation does not add `user_id` or retry automatically.

Do not run tests against production. Do not require a live database for SDK unit tests.

## Conflict protocol
If existing files, backend OpenAPI, teammate changes, or this prompt disagree:
1. Stop before making a conflicting change.
2. State the exact file/route/field conflict.
3. Explain the smallest safe resolution.
4. Ask the developer for approval.
Never silently change the shared API contract.

## Workflow and output
Work in small, reviewable steps. Before each implementation step, state the files to be created/changed. After each step, run relevant checks and report:
- files changed
- commands run
- test results
- unresolved questions/blockers

Do not claim dependencies were installed unless installation succeeded in this environment. Do not claim compatibility with Python 3.15.2 unless verified.
