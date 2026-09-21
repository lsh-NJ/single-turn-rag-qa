"""请求级上下文。

request id 只用于串联一次请求的日志和响应，不承担认证或授权语义。
"""

from __future__ import annotations

import re
import uuid
from contextvars import ContextVar, Token

REQUEST_ID_HEADER = "X-Request-ID"
REQUEST_ID_MAX_LENGTH = 64
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

_request_id_var: ContextVar[str | None] = ContextVar(
    "request_id",
    default=None,
)


def normalize_request_id(raw_request_id: str | None) -> str:
    """沿用合法入站 request id，否则生成新的 UUID。"""
    if raw_request_id is not None and _REQUEST_ID_PATTERN.fullmatch(
        raw_request_id
    ):
        return raw_request_id
    return uuid.uuid4().hex


def set_request_id(request_id: str) -> Token[str | None]:
    """在当前异步上下文绑定 request id，返回 reset token。"""
    return _request_id_var.set(request_id)


def reset_request_id(token: Token[str | None]) -> None:
    """恢复当前上下文上一层 request id。"""
    _request_id_var.reset(token)


def get_request_id() -> str | None:
    """读取当前上下文的 request id；进程级任务可能没有。"""
    return _request_id_var.get()
