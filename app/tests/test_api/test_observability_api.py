import logging

from httpx import AsyncClient

import app.core.middleware as middleware


async def test_health_generates_request_id(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None
    assert len(request_id) == 32


async def test_health_preserves_valid_request_id(client: AsyncClient) -> None:
    response = await client.get(
        "/health",
        headers={"X-Request-ID": "trace-123_ABC.def"},
    )

    assert response.headers["X-Request-ID"] == "trace-123_ABC.def"


async def test_health_replaces_invalid_request_id(client: AsyncClient) -> None:
    response = await client.get(
        "/health",
        headers={"X-Request-ID": "bad/id!"},
    )

    request_id = response.headers["X-Request-ID"]
    assert request_id != "bad/id!"
    assert len(request_id) == 32


async def test_access_log_contains_structured_request_fields(
    client: AsyncClient,
    caplog,
    monkeypatch,
) -> None:
    # Alembic 的 fileConfig 会禁用配置中未声明的既有 logger；测试中显式恢复。
    monkeypatch.setattr(middleware.logger, "disabled", False)
    monkeypatch.setattr(middleware.logger, "propagate", True)

    with caplog.at_level(logging.INFO, logger="app.access"):
        await client.get("/health", headers={"X-Request-ID": "trace-log"})

    access_records = [
        record
        for record in caplog.records
        if record.name == "app.access"
        and record.getMessage() == "http request completed"
    ]
    assert len(access_records) == 1
    record = access_records[0]
    assert record.method == "GET"
    assert record.path == "/health"
    assert record.status_code == 200
    assert isinstance(record.duration_ms, float)


async def test_metrics_endpoint_exposes_http_metrics(client: AsyncClient) -> None:
    await client.get("/health")
    response = await client.get("/metrics")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    body = response.text
    assert "# TYPE http_requests_total counter" in body
    assert (
        'http_requests_total{method="GET",path="/health",status="200"} 1'
        in body
    )
    assert "# TYPE http_request_duration_seconds histogram" in body
    assert "# TYPE http_requests_in_progress gauge" in body
    assert "http_requests_in_progress 1" in body
