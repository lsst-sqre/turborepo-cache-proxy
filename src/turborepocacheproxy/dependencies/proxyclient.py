"""HTTP client dependency for specialized for the Turborepo cache proxying."""

from __future__ import annotations

import httpx2

from ..config import config

__all__ = [
    "ACCEPT_ENCODING",
    "ProxyClientDependency",
    "proxy_client",
]

ACCEPT_ENCODING = "gzip, deflate"
"""Encodings offered to the backend for a caller that sent none.

The proxy returns the backend's response body to the caller as received,
without decoding it, so whatever it offers the backend here is offered on
the caller's behalf. Left to itself, HTTPX2 offers every encoding that it can
decode, which with Python 3.14 includes ``zstd``. That would let the backend
send a caller that never asked for it a body in an encoding it may not
support. This keeps the value that the proxy has always sent. A caller's own
``Accept-Encoding`` header replaces it.
"""


class ProxyClientDependency:
    """Provides an ``httpx2.AsyncClient`` as a dependency specialized for
    Turborepo cache proxying.

    Notes
    -----
    The application must call ``proxy_client.aclose()`` in the
    application lifespan hook:

    .. code-block:: python

       from collections.abc import AsyncGenerator
       from contextlib import asynccontextmanager

       from fastapi import FastAPI


       @asynccontextmanager
       async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
           yield
           await proxy_client.aclose()


       app = FastAPI(lifespan=lifespan)
    """

    def __init__(self) -> None:
        self.http_client: httpx2.AsyncClient | None = None

    async def __call__(self) -> httpx2.AsyncClient:
        """Return the cached ``httpx2.AsyncClient``."""
        if not self.http_client:
            timeout = httpx2.Timeout(
                connect=5.0,
                read=None,  # No read timeout for large downloads
                write=None,  # No write timeout for large uploads
                pool=10.0,
            )
            limits = httpx2.Limits(
                max_connections=100,
                max_keepalive_connections=20,
                keepalive_expiry=30.0,
            )
            self.http_client = httpx2.AsyncClient(
                timeout=timeout,
                limits=limits,
                base_url=str(config.cache_url),
            )
            # Replace the client's default in place. Passing ``headers`` to
            # the client would also move the header after the others.
            self.http_client.headers["Accept-Encoding"] = ACCEPT_ENCODING
        return self.http_client

    async def aclose(self) -> None:
        """Close the ``httpx2.AsyncClient``."""
        if self.http_client:
            await self.http_client.aclose()
            self.http_client = None


proxy_client = ProxyClientDependency()
"""The dependency that will return the HTTP client."""
