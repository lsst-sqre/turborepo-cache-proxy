"""Tests for the turborepocacheproxy.handlers.internal module and routes."""

from __future__ import annotations

import pytest
import respx
from httpx import Response
from httpx2 import AsyncClient

from turborepocacheproxy.config import config

BACKEND_URL = str(config.cache_url)


@pytest.mark.asyncio
async def test_get_index(client: AsyncClient) -> None:
    """Test ``GET /``."""
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == config.name
    assert isinstance(data["version"], str)
    assert isinstance(data["description"], str)
    assert isinstance(data["repository_url"], str)


@pytest.mark.asyncio
async def test_healthcheck_backend_healthy(
    client: AsyncClient, httpx2_mock: respx.Router
) -> None:
    """Test GET /healthcheck when backend is healthy."""
    # Mock backend status endpoint to return healthy response
    httpx2_mock.route(
        method="GET",
        url__regex=r".*/v8/artifacts/status",
    ).mock(
        return_value=Response(
            200,
            json={"status": "enabled", "version": "1.0.0"},
        )
    )

    # Request healthcheck
    response = await client.get("/healthcheck")

    # Verify healthy response
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["cache_backend"] == "available"
    assert data["cache_url"] == BACKEND_URL


@pytest.mark.asyncio
async def test_healthcheck_backend_unavailable(
    client: AsyncClient, httpx2_mock: respx.Router
) -> None:
    """Test GET /healthcheck when backend is unreachable."""
    # Mock backend to raise connection error
    route = httpx2_mock.route(
        method="GET",
        url__regex=r".*/v8/artifacts/status",
    ).mock(side_effect=Exception("Connection refused"))

    # Request healthcheck
    response = await client.get("/healthcheck")

    # Verify unhealthy response
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "unhealthy"
    assert data["cache_backend"] == "unavailable"
    assert data["cache_url"] == BACKEND_URL

    # Verify that the mocked backend is what made it unhealthy. A request
    # that escaped the mock would also fail and produce the same response.
    assert route.call_count == 1


@pytest.mark.asyncio
async def test_healthcheck_backend_error(
    client: AsyncClient, httpx2_mock: respx.Router
) -> None:
    """Test GET /healthcheck when backend returns error."""
    # Mock backend to return 500 error
    route = httpx2_mock.route(
        method="GET",
        url__regex=r".*/v8/artifacts/status",
    ).mock(
        return_value=Response(
            500,
            json={"error": "Internal server error"},
        )
    )

    # Request healthcheck
    response = await client.get("/healthcheck")

    # Verify unhealthy response
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "unhealthy"
    assert data["cache_backend"] == "unavailable"
    assert data["cache_url"] == BACKEND_URL

    # Verify that the mocked backend is what made it unhealthy. A request
    # that escaped the mock would also fail and produce the same response.
    assert route.call_count == 1


@pytest.mark.asyncio
async def test_healthcheck_backend_request(
    client: AsyncClient, httpx2_mock: respx.Router
) -> None:
    """Test the request that the health check sends to the backend."""
    route = httpx2_mock.route(
        method="GET",
        url__regex=r".*/v8/artifacts/status",
    ).mock(return_value=Response(200, json={"status": "enabled"}))

    response = await client.get("/healthcheck")

    assert response.status_code == 200
    assert route.call_count == 1
    backend_request = route.calls[0].request
    assert backend_request.url == f"{BACKEND_URL}v8/artifacts/status"
    assert backend_request.headers.get_list("accept-encoding") == [
        "gzip, deflate"
    ]
    assert backend_request.extensions["timeout"] == {
        "connect": 5.0,
        "read": 5.0,
        "write": 5.0,
        "pool": 5.0,
    }
