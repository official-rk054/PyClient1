# Deployment Guide — PyClient

## 1. Prerequisites
- Python `>=3.11` (tested on Python 3.15.2).
- Network reachability from the host application to the FastAPI backend over HTTPS.

## 2. Build Distributable Artifacts
From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install build
.\.venv\Scripts\python.exe -m build
```

Artifacts are written to `dist/`:
- `pyclient-0.1.0-py3-none-any.whl`
- `pyclient-0.1.0.tar.gz`

## 3. Clean Environment Installation
Create a fresh virtual environment on the target host and install the built wheel:

```powershell
py -3.15 -m venv .venv-prod
.\.venv-prod\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install dist\pyclient-0.1.0-py3-none-any.whl
```

Verify the import and CLI entry point:

```powershell
python -c "from pyclient import ProductClient; print(ProductClient)"
pyclient --help  # or run `pyclient` interactively
```

## 4. Production Environment Configuration
Set environment variables via your secret manager or runtime environment (do not commit `.env` files):

```text
PYCLIENT_BASE_URL=https://api.your-domain.com/api/v1
PYCLIENT_TIMEOUT=10
```

- Always use `https://` in staging and production; TLS verification (`verify=True`) is enforced by the SDK.
- Never embed credentials in `PYCLIENT_BASE_URL`.

## 5. Pre-Deployment Checks & Smoke Test
Run unit tests before packaging:

```powershell
.\.venv\Scripts\pytest.exe -m "not integration" -v
```

Run a non-destructive read-only smoke test against staging after confirming the backend OpenAPI schema:

```python
from pyclient import ProductClient

with ProductClient() as client:
    assert client.base_url.startswith("https://")
```

## 6. Rollback Considerations
- PyClient is a stateless HTTP client library with no database migrations or disk state.
- Rolling back simply requires reinstalling the previous wheel version (`pip install pyclient==<previous-version>`) in the host application's virtual environment.
