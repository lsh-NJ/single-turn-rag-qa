"""统一的结构化日志配置。

设计目标：
- 生产日志是 JSON，便于检索和聚合；
- 自动注入 request id；
- 默认不把异常堆栈写入日志，避免上游响应正文或敏感数据泄露；
- 不删除已有 handler，避免破坏测试框架或宿主进程的日志采集。
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import UTC, datetime
from typing import Any

from app.core.request_context import get_request_id

_SENSITIVE_KEY_PARTS = (
    "password",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
)
_SENSITIVE_EXACT_KEYS = frozenset(
    {
        "answer",
        "body",
        "content",
        "document",
        "error_message",
        "message",
        "prompt",
        "query",
        "question",
        "text",
    }
)
_SENSITIVE_KEY_SUFFIXES = (
    "_answer",
    "_body",
    "_content",
    "_document",
    "_message",
    "_prompt",
    "_query",
    "_question",
    "_text",
)
_RESERVED_LOG_RECORD_ATTRS = frozenset(
    {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "module",
        "msecs",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "taskName",
        "thread",
        "threadName",
    }
)


def _traceback_enabled() -> bool:
    raw_value = os.getenv("LOG_EXCEPTION_TRACEBACK", "false")
    return raw_value.strip().lower() in {"1", "true", "yes", "on"}


def _is_sensitive_key(key: str) -> bool:
    normalized = key.lower()
    if any(part in normalized for part in _SENSITIVE_KEY_PARTS):
        return True
    if normalized in _SENSITIVE_EXACT_KEYS:
        return True
    return normalized.endswith(_SENSITIVE_KEY_SUFFIXES)


def _redact_value(key: str, value: Any) -> Any:
    if _is_sensitive_key(key):
        return "[REDACTED]"
    return value


class RequestIdFilter(logging.Filter):
    """给日志记录补上当前 request id；没有请求上下文时用 ``-``。"""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id() or "-"
        return True


class JsonFormatter(logging.Formatter):
    """把 LogRecord 序列化为单行 JSON。"""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None)
            or get_request_id()
            or "-",
        }

        for key, value in record.__dict__.items():
            if key in _RESERVED_LOG_RECORD_ATTRS or key.startswith("_"):
                continue
            payload[key] = _redact_value(key, value)

        if record.exc_info is not None:
            exception_type = record.exc_info[0]
            payload["exception_type"] = (
                exception_type.__name__
                if exception_type is not None
                else "UnknownError"
            )
            if _traceback_enabled():
                payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(
            payload,
            ensure_ascii=False,
            default=str,
            sort_keys=True,
        )


_CONFIGURED = False


def _resolve_level() -> int:
    raw_level = os.getenv("LOG_LEVEL", "INFO").upper()
    try:
        return int(raw_level)
    except ValueError:
        level = logging.getLevelName(raw_level)
        if isinstance(level, int):
            return level
    return logging.INFO


def configure_logging() -> None:
    """安装 JSON handler；重复调用是幂等的。"""
    global _CONFIGURED
    if _CONFIGURED:
        return

    root_logger = logging.getLogger()
    root_logger.setLevel(_resolve_level())

    already_configured = any(
        getattr(handler, "_app_json_handler", False)
        for handler in root_logger.handlers
    )
    if not already_configured:
        handler = logging.StreamHandler(sys.stderr)
        handler.__dict__["_app_json_handler"] = True
        handler.setFormatter(JsonFormatter())
        handler.addFilter(RequestIdFilter())
        root_logger.addHandler(handler)

    # Uvicorn 默认自带 handler 且 propagate=False；转到 root 后统一 JSON 输出。
    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uvicorn_logger = logging.getLogger(logger_name)
        uvicorn_logger.handlers.clear()
        uvicorn_logger.propagate = True
        uvicorn_logger.setLevel(logging.NOTSET)
    # 访问日志由 RequestContextMiddleware 统一记录，避免重复和格式不一致。
    logging.getLogger("uvicorn.access").disabled = True

    _CONFIGURED = True
