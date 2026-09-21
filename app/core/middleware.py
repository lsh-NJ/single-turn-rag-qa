"""HTTP request 上下文、访问日志与指标采集中间件。"""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.metrics import MetricsRegistry
from app.core.request_context import (
    REQUEST_ID_HEADER,
    normalize_request_id,
    reset_request_id,
    set_request_id,
)

logger = logging.getLogger("app.access")

ScopeDict = dict[str, Any]
ASGIReceive = Callable[[], Awaitable[Message]]
ASGISend = Callable[[Message], Awaitable[None]]


class RequestContextMiddleware:
    """纯 ASGI 中间件，避免 BaseHTTPMiddleware 的 contextvar 传播问题。"""

    def __init__(self, app: ASGIApp, *, metrics: MetricsRegistry) -> None:
        self.app = app
        self.metrics = metrics

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        typed_scope: ScopeDict = dict(scope)
        request_id = normalize_request_id(
            Headers(scope=scope).get(REQUEST_ID_HEADER)
        )
        typed_scope.setdefault("state", {})
        typed_scope["state"]["request_id"] = request_id

        request_id_token = set_request_id(request_id)
        started_at = time.perf_counter()
        status_code = 500
        error_type: str | None = None

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                headers = MutableHeaders(scope=message)
                headers[REQUEST_ID_HEADER] = request_id
            await send(message)

        self.metrics.change_gauge(
            "http_requests_in_progress",
            1,
        )
        try:
            await self.app(typed_scope, receive, send_wrapper)
        except Exception as exc:
            error_type = type(exc).__name__
            raise
        finally:
            duration_seconds = time.perf_counter() - started_at
            route = typed_scope.get("route")
            path = getattr(route, "path", None) or "unmatched"
            method = str(typed_scope.get("method", ""))
            self.metrics.change_gauge(
                "http_requests_in_progress",
                -1,
            )
            self.metrics.record_http_request(
                method=method,
                path=path,
                status_code=status_code,
                duration_seconds=duration_seconds,
            )
            extra: dict[str, object] = {
                "method": method,
                "path": path,
                "status_code": status_code,
                "duration_ms": round(duration_seconds * 1000, 3),
            }
            if error_type is not None:
                extra["error_type"] = error_type
            logger.log(
                logging.ERROR if error_type is not None else logging.INFO,
                "http request completed",
                extra=extra,
            )
            reset_request_id(request_id_token)
