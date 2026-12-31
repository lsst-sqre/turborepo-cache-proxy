# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

turborepo-cache-proxy is a FastAPI-based HTTP proxy that sits in front of a Turborepo remote cache (Ductors implementation). It exchanges Gafaelfawr access tokens for static Bearer tokens and rewrites paths to allow deployment with a URL prefix (e.g., `/turborepo-cache/`) while the backend expects root paths.

## Development Commands

### Setup

```bash
make init              # Set up dev environment (uv sync + prek install)
make update            # Update dependencies and hooks (make update-deps), then make init
make update-deps       # Update uv.lock, the hook pins and the uv version (releases at least 7 days old)
```

### Testing & Linting

```bash
uv run --only-group=tox tox run -e py          # Run pytest with coverage
uv run --only-group=tox tox run -e lint        # Run the hooks with prek
uv run --only-group=tox tox run -e typing      # Run mypy type checking
uv run --only-group=tox tox run -e coverage-report  # Generate coverage report
# Run all checks (used in CI):
uv run --only-group=tox tox run -e lint,typing,py,coverage-report
```

### Running Individual Tests

```bash
uv run --only-group=tox tox run -e py -- tests/handlers/external_test.py  # Run specific test file
uv run --only-group=tox tox run -e py -- tests/handlers/external_test.py::test_function_name  # Run specific test
uv run --only-group=tox tox run -e py -- -k "pattern"    # Run tests matching pattern
```

## Architecture

### Request Flow

1. **External requests** arrive at `/turborepo-cache/*` (configured via `config.path_prefix`)
2. **external_router** (`handlers/external.py`) catches all requests with a catch-all route `/{path:path}`
3. **handle_proxy_request** performs the core proxy logic:
   - Strips the path prefix to get the backend path
   - Filters hop-by-hop headers (Connection, Transfer-Encoding, Host, etc.)
   - Adds static Bearer token authentication for the backend cache
   - Streams the request body to the backend
   - Streams the response back to the client without modification
4. **Backend cache** (Ductors Turborepo cache) at `config.cache_url` receives the proxied request

### Key Components

**Configuration** (`config.py`):

- Environment-based settings with `TURBOREPO_CACHE_PROXY_` prefix
- `cache_url`: Backend Turborepo cache URL
- `cache_token`: Static Bearer token for backend authentication
- `path_prefix`: External URL prefix (default: `/turborepo-cache`)
- `slack_webhook`: Optional Slack alerting for errors

**Dependencies** (`dependencies/proxyclient.py`):

- `ProxyClientDependency`: Provides a specialized `httpx2.AsyncClient` for proxying
- Configured with no read/write timeouts (handles large artifact uploads/downloads)
- Connection pooling (max 100 connections, 20 keepalive)
- Must be closed in app lifespan hook

**Handlers**:

- `internal_router` (`handlers/internal.py`): Serves `/` for health checks and metadata (not externally visible)
- `external_router` (`handlers/external.py`): Serves `/turborepo-cache/*` for cache operations

**Application** (`main.py`):

- FastAPI app with Safir middleware (XForwardedMiddleware for proxy headers)
- Lifespan management for HTTP client cleanup
- Slack error reporting via SlackRouteErrorHandler (if configured)
- OpenAPI docs at `{path_prefix}/docs`

### Testing

Tests use:

- `pytest` with `pytest-asyncio` for async test support
- `asgi-lifespan` to manage app startup/shutdown in tests
- The `httpx2_mock` fixture from `pytest-httpx2` (a `respx` router) for mocking HTTP requests to the backend cache
- `httpx2.AsyncClient` with `ASGITransport` for testing the FastAPI app

Test fixtures in `tests/conftest.py`:

- `app`: FastAPI app wrapped in LifespanManager
- `client`: AsyncClient configured to talk to test app

The application, Safir, and the test client all use HTTPX2, but `respx` still speaks HTTPX:

- Mock the backend with `httpx2_mock`, never with `respx_mock` or a plain `respx.mock`. Those patch HTTPX only, so an HTTPX2 client's requests pass them by and go to the real network. A test that expects a failure (the 503 health check tests) can still pass that way, so those tests also assert that the mocked route was called.
- A mocked `return_value` must be an `httpx.Response`. That is the only reason `httpx` and `respx` remain development dependencies. Nothing in `src/` may import `httpx` or `httpcore`.
- `httpx2_mock` fails a test that registers a route it never calls. Mark a test that means to leave a route uncalled with `@pytest.mark.httpx2(assert_all_called=False)`.
- `httpx` and `httpx2` classes are unrelated, and mypy does not flag a mix-up: `Depends()` returns `Any`, so a handler's client annotation is never checked against what the dependency provides, and an `except httpx.ConnectError` that can never match an HTTPX2 error is not a type error.

The proxy returns response bodies without decoding them, so what it sends the backend matters to callers. `ACCEPT_ENCODING` in `dependencies/proxyclient.py` fixes the `Accept-Encoding` offered for callers that send none, because HTTPX2 would otherwise also offer `zstd`. The tests at the end of `tests/handlers/external_test.py` pin this, upload framing, the timeouts, and the passthrough of encoded bodies and redirects. Add to them rather than trimming them when changing the client.

## Technology Stack

- **FastAPI**: Web framework
- **Safir**: Rubin Observatory's FastAPI utilities (logging, middleware, Slack alerts)
- **HTTPX2** (`httpx2`): Async HTTP client for proxying, also used by Safir
- **Pydantic**: Configuration and data validation
- **uv**: Dependency management and tooling
- **tox**: Test automation
- **Ruff**: Linting and formatting
- **mypy**: Type checking

## Code Style

- Python 3.14 required
- Strict type checking enabled (mypy with strict settings)
- Import sorting via Ruff (isort rules)
- Shared Ruff configuration in `ruff-shared.toml`
- All FastAPI dependencies use `Annotated` type hints
- Structured logging via structlog

## Hooks and Dependency Updates

- **Hooks:** prek runs the hooks in `.pre-commit-config.yaml` (`ruff-check`, `ruff-format`, pre-commit-hooks v6, and `uv-lock`). Each hook repository is pinned to a commit SHA with a `# frozen: <tag>` comment. Update the pins with `make update-deps` (`prek autoupdate --freeze --cooldown-days 7`, with the `--exclude-tag` patterns in `PREK_EXCLUDE_TAGS` that skip pre-release tags); **never run a plain `prek autoupdate`**, which puts tags back and takes pre-releases. A pinned hook still installs its tool from PyPI.
- **`make update-deps`:** runs `uv lock --upgrade --exclude-newer "7 days"` followed by a plain `uv lock`, the `prek autoupdate` command above, and `scripts/update-uv-version.sh` (`UV_VERSION` in the workflows and the uv image in the `Dockerfile`). The packages in `uv.lock`, the hooks and uv itself all move to the newest release that is at least seven days old. The packages in `UV_COOLDOWN_EXEMPT` in the `Makefile` (the ones Rubin publishes: safir, safir-logging) are exempt and move to their newest release; add a name to that variable to exempt another package. The plain `uv lock` removes the cutoff that the first command records in `uv.lock`; with that record, `uv lock --check` and the `--locked` commands fail. A locked release that is less than seven days old moves back to an older one unless the package is exempt; `uv lock --upgrade-package <name>` takes it again. When `pyproject.toml` requires a release that young, the target fails with "No solution found"; the README section "When the wait blocks a release you need" describes the temporary exemption and pin that get around both. Don't set `exclude-newer` under `[tool.uv]`: it would also apply to Dependabot's uv runs and to every `uv sync`. The Periodic CI workflow runs this target before its tests.
- **Dependabot:** monthly grouped pull requests for the GitHub Actions, the Docker base image, `uv` (the dependencies that `pyproject.toml` names, together with `uv.lock`) and `pre-commit` (the hook pins, commit and `# frozen:` comment together). Each of these updates waits seven days before it takes a release; security updates don't wait. A package that is only in `uv.lock` moves with `make update-deps` or a security update. `UV_VERSION` in the workflows and the uv image in the `Dockerfile` move **only** with `make update-deps`; nothing compares them with the `uv` pin in `uv.lock` or the `uv-lock` hook, which Dependabot can raise on its own.

## Environment Variables

Set these when running locally (prefix: `TURBOREPO_CACHE_PROXY_`):

- `CACHE_URL`: Backend Turborepo cache URL (required)
- `CACHE_TOKEN`: Static Bearer token for backend (required)
- `PATH_PREFIX`: URL prefix (default: `/turborepo-cache`)
- `LOG_LEVEL`: Logging level (default: INFO)
- `LOG_PROFILE`: Logging profile (default: development)
- `SLACK_WEBHOOK`: Optional Slack webhook for alerts
