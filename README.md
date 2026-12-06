# PyClient

Database-independent Python SDK for the Product Management System FastAPI backend, aligned with [openapi.json](file:///C:/Users/ATHIKA/Desktop/PyClient1/openapi.json).

## Architecture
- Communicates exclusively with the FastAPI backend over HTTP/HTTPS using `httpx`.
- Independent of backend storage (works unchanged across MongoDB, MySQL, and Neo4j).
- Enforces finite timeouts, TLS certificate verification (`verify=True`), `follow_redirects=False`, zero automatic retries on `POST`, and in-memory HTTP Basic Authentication (`httpx.BasicAuth`).
- Provides both an interactive CLI (`pyclient` / `python -m pyclient.cli`) and typed dataclass request/response models (`UserResponse`, `CategoryResponse`, `ProductResponse`, `SpecificationResponse`, `OrderCreate`, `OrderItemCreate`, `OrderStatusUpdate`, `OrderResponse`, `MessageResponse`) with strict runtime validation.
- Does not duplicate backend authorization or business logic; server-side authorization is authoritative.

## Python Requirements
- Python `>=3.11` (verified on **Python 3.15.2** on Windows 11).

## Installation

```powershell
cd "C:\Users\ATHIKA\Desktop\PyClient1"
py -3.15 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
```

## Configuration
Copy `.env.example` to `.env` for local development (never commit `.env`):

```powershell
Copy-Item .env.example .env
```

Supported environment variables:
- `PYCLIENT_BASE_URL` — Backend URL (use `https://...` in hosted/production environments; `http://127.0.0.1:8000/api/v1` is for local development only).
- `PYCLIENT_TIMEOUT` — Finite positive request timeout in seconds (default: `10`).

## Interactive CLI

After installing (`python -m pip install -e .`), run the interactive CLI:

```powershell
pyclient
```

Or run directly as a module:

```powershell
python -m pyclient.cli
```

Startup prompts for:
1. FastAPI backend URL (e.g. `https://api.example.com` or `http://127.0.0.1:8000`)
2. Username
3. Password (hidden input via `getpass`)

Credentials are verified via `GET /api/v1/auth/me` using HTTP Basic Authentication:
- **Admin (`role == "admin"`):** `1. Create Product` (with category selection and integer `price_paise`), `2. Modify Product`, `3. Delete Product`, `4. Search Product`, `5. Exit`.
- **Normal user (`role == "user"`):** `1. Search Product`, `2. Exit`.

## Usage

### Client Lifecycle & Context Manager

```python
from pyclient import ProductClient

with ProductClient(base_url="http://127.0.0.1:8000", timeout=10.0) as client:
    # client.base_url normalizes to http://127.0.0.1:8000/api/v1
    print(client.health())
    print(client.is_authenticated)
```

Or manage lifecycle explicitly:

```python
client = ProductClient()  # reads PYCLIENT_BASE_URL and PYCLIENT_TIMEOUT from .env / env
try:
    ...
finally:
    client.close()
```

### Authentication

```python
with ProductClient(base_url="https://api.example.com") as client:
    user = client.auth.register("alice", "password123")  # public; returns UserResponse
    me = client.auth.login("alice", "password123")  # configures HTTP Basic Auth and verifies via GET /auth/me
    current_user = client.auth.me()  # returns UserResponse
    client.logout()  # clears in-memory Basic Auth credentials
```

### Categories, Products, Specifications, and Orders

```python
from pyclient import OrderItemCreate, ProductClient

with ProductClient(base_url="https://api.example.com") as client:
    client.auth.login("alice", "password123")

    categories = client.categories.list(skip=0, limit=50)
    category = client.categories.get("<category-uuid>")

    products = client.products.list(
        name="laptop",
        category_id="<category-uuid>",
        include_inactive=False,
        skip=0,
        limit=50,
    )
    product = client.products.get("<product-uuid>")
    specs = client.specifications.list_for_product("<product-uuid>", skip=0, limit=50)

    # Order ownership is derived by the server from the authenticated user; user_id is rejected
    order = client.orders.create([OrderItemCreate(product_id=product.product_id, quantity=1)])
    orders = client.orders.list(status="pending", skip=0, limit=50)
    fetched = client.orders.get(order.order_id)
```

### Exception Handling

```python
from pyclient import (
    APIError,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NetworkError,
    NotFoundError,
    PyClientError,
    ServerError,
    TimeoutError,
    ValidationError,
)

try:
    client.products.list()
except AuthenticationError:
    ...  # 401
except AuthorizationError:
    ...  # 403
except NotFoundError:
    ...  # 404
except ConflictError:
    ...  # 409
except ValidationError:
    ...  # 400 / 422
except ServerError:
    ...  # 5xx
except TimeoutError:
    ...  # finite timeout exceeded
except NetworkError:
    ...  # connection/TLS/transport failure
except PyClientError:
    ...  # base SDK exception
```

## Running Tests

### Unit Tests (mocked HTTP via `respx`, no live database)

```powershell
.\.venv\Scripts\pytest.exe -m "not integration" -v
```

### Integration Tests (live non-production FastAPI backend)

```powershell
$env:PYCLIENT_INTEGRATION_ENABLED="1"
$env:PYCLIENT_BASE_URL="http://127.0.0.1:8000/api/v1"
$env:PYCLIENT_TEST_USERNAME="test_user"
$env:PYCLIENT_TEST_PASSWORD="test_user_password"
$env:PYCLIENT_ADMIN_USERNAME="test_admin"
$env:PYCLIENT_ADMIN_PASSWORD="test_admin_password"
.\.venv\Scripts\pytest.exe -m integration -v
```

Integration tests are skipped automatically when these environment variables are not set.

## Building and Installing the Package

```powershell
python -m pip install build
python -m build
```

This produces `.whl` and `.tar.gz` artifacts in `dist/`. See [DEPLOYMENT.md](file:///C:/Users/ATHIKA/Desktop/PyClient1/DEPLOYMENT.md) for clean-environment installation and deployment steps.

## Current Limitations & Backend Dependencies
- Live integration tests are skipped until a non-production FastAPI backend and test/admin credentials are configured.
