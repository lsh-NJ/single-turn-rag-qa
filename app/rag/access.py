"""RAG 访问上下文（Week 19 Day 3）。

检索层不仅要知道查询哪个 tenant，还要知道“谁在查、角色是什么”，
才能在 SQL 层做文档级 ACL 过滤。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RagAccessContext:
    """一次 RAG 检索的 actor 访问上下文。"""

    tenant_key: str
    actor_id: int
    is_admin: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.tenant_key, str) or not self.tenant_key.strip():
            raise ValueError("tenant_key must be a non-empty string")
        if not isinstance(self.actor_id, int) or isinstance(self.actor_id, bool):
            raise TypeError("actor_id must be an integer")
        if self.actor_id <= 0:
            raise ValueError("actor_id must be positive")
        if not isinstance(self.is_admin, bool):
            raise TypeError("is_admin must be a boolean")
