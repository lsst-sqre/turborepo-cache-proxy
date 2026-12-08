# Change log

turborepo-cache-proxy is versioned with [semver](https://semver.org/).
Dependencies are updated to the latest available version during each release, and aren't noted here.

Find changes for the upcoming release in the project's [changelog.d directory](https://github.com/lsst-sqre/turborepo-cache-proxy/tree/main/changelog.d/).

<!-- scriv-insert-here -->

<a id='changelog-1.0.7'></a>
## 1.0.7 (2026-12-08)

### Bug fixes

- A redirect from the cache backend whose `Location` header is not a valid URL is now returned to the caller as the backend sent it. The proxy does not follow redirects, but HTTPX parsed the header anyway and the proxy answered such a response with a 500.

### Other changes

- Switch from HTTPX to [HTTPX2](https://pydantic.dev/docs/httpx2/get-started/migration/) for requests to the cache backend, and require Safir 16.0.0, which switched all of its interfaces to HTTPX2 because HTTPX is no longer publicly maintained. The application now uses HTTPX2 throughout, including for the Slack alerts that Safir posts. What callers receive is unchanged apart from the redirect fix above, and so is what the backend receives, with one exception: a request that the proxy originates itself (the health check) or that a caller sends without a `User-Agent` now carries `User-Agent: python-httpx2/<version>` rather than `python-httpx/<version>`. The proxy still offers the backend `Accept-Encoding: gzip, deflate` on behalf of a caller that sends none, rather than the `gzip, deflate, zstd` that HTTPX2 would offer by default.
- Operators may notice two other effects of HTTPX2. TLS certificates are verified against the operating system's trust store rather than the certifi bundle, which applies to an `https` cache URL and to Slack; `SSL_CERT_FILE` and `SSL_CERT_DIR` are still honored. Log messages from the HTTP client come from the `httpx2` and `httpcore2` loggers rather than `httpx` and `httpcore`.
- Update pinned dependencies and pre-commit hooks, including Safir 16.0.0, FastAPI 0.165.2, Uvicorn 0.56.0, and uv 0.13.13. uv is updated in the Dockerfile, CI, and pre-commit configuration as well as `uv.lock`. Since Uvicorn 0.55.0, the access log shows the request target as the client sent it, with its percent-encoding intact, rather than the decoded path.

<a id='changelog-1.0.6'></a>
## 1.0.6 (2026-11-19)

### Other changes

- Update pinned dependencies and pre-commit hooks, including FastAPI 0.165.0, Starlette 1.10.0, Pydantic 2.14.4, Safir 15.2.3, Uvicorn 0.54.0, and uv 0.13.9. FastAPI now depends on `opentelemetry-api`, which is locked at 1.45.2.

<a id='changelog-1.0.5'></a>
## 1.0.5 (2026-10-21)

### Other changes

- Update certifi to 2026.10.19 and uv to 0.13.4 ([GHSA-6q48-6c7w-9gw2](https://github.com/advisories/GHSA-6q48-6c7w-9gw2), [GHSA-hq85-5cpj-mr62](https://github.com/advisories/GHSA-hq85-5cpj-mr62)). Earlier versions of both trust the `emSign ECC Root CA - G3` root certificate, whose intermediate CAs have compromised private keys. uv is updated in the Dockerfile, CI, and pre-commit configuration as well as `uv.lock`. The rebuilt image also picks up Debian's `ca-certificates` security update ([DSA-6572-1](https://security-tracker.debian.org/tracker/DSA-6572-1)), which removes the same root from the system trust store.
- Include the Dependabot security updates for PyJWT 2.15.0, urllib3 2.8.0, and virtualenv 21.7.13.

<a id='changelog-1.0.4'></a>
## 1.0.4 (2026-09-14)

### Other changes

- Update pinned dependencies and pre-commit hooks.

<a id='changelog-1.0.3'></a>
## 1.0.3 (2026-07-20)

### Other changes

- Update pinned dependencies and pre-commit hooks.

<a id='changelog-1.0.2'></a>
## 1.0.2 (2026-06-15)

### Bug fixes

- Fix the container failing to start with an `exec .../uvicorn: permission denied` (or `no such file or directory`) error when running as a non-root user, as it does under the Phalanx `securityContext`. The 1.0.1 base image bump to Python 3.14 left the project still pinned to Python 3.13, so `uv` built the virtualenv against a downloaded interpreter under `/root` that the runtime image never copies, leaving the interpreter symlink dangling. The project now targets Python 3.14 to match the base image, so the virtualenv uses the system interpreter that is present in the runtime image.

### Other changes

- Pin the runtime `appuser` to UID/GID 1000 (matching the Phalanx `securityContext`) and copy the virtualenv with `--chown=appuser:appuser` so it is owned by the user the container runs as.

<a id='changelog-1.0.1'></a>
## 1.0.1 (2026-06-12)

### Other changes

- Update the Docker base image to Python 3.14.

<a id='changelog-1.0.0'></a>
## 1.0.0 (2025-10-23)

### New features

- Initial implementation of the Turborepo cache proxy server, now working in the Roundtable environment for internal Rubin Observatory use.
