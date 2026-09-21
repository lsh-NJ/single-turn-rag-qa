"""审计日志服务（Week 19 Day 4）。

审计记录只允许结构化、非敏感字段。detail 中的键名如果看起来像
密码 / token / secret / 正文，必须 fail-closed，避免误把敏感内容写进日志。
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog

_FORBIDDEN_DETAIL_KEY_PARTS = (
    "password",
    "token",
    "secret",
    "api_key",
    "content",
    "question",
    "answer",
    "prompt",
)


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record(
        self,
        *,
        tenant_id: str,
        actor_user_id: int | None,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        result: str = "success",
        detail: Mapping[str, Any] | None = None,
    ) -> AuditLog:
        self._validate_text("tenant_id", tenant_id)
        self._validate_text("action", action, max_length=64)
        self._validate_text("resource_type", resource_type, max_length=64)
        if resource_id is not None:
            self._validate_text("resource_id", resource_id, max_length=255)
        if result not in {"success", "failure"}:
            raise ValueError("result must be success or failure")
        if actor_user_id is not None and (
            isinstance(actor_user_id, bool)
            or not isinstance(actor_user_id, int)
            or actor_user_id <= 0
        ):
            raise ValueError("actor_user_id must be a positive integer or None")

        cleaned_detail = self._clean_detail(detail)
        log = AuditLog(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            result=result,
            detail=cleaned_detail,
        )
        self._session.add(log)
        await self._session.flush()
        return log

    async def record_and_commit(
        self,
        *,
        tenant_id: str,
        actor_user_id: int | None,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        result: str = "success",
        detail: Mapping[str, Any] | None = None,
    ) -> AuditLog:
        log = await self.record(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            result=result,
            detail=detail,
        )
        await self._session.commit()
        return log

    @staticmethod
    def _validate_text(
        name: str,
        value: object,
        *,
        max_length: int | None = None,
    ) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string")
        if max_length is not None and len(value) > max_length:
            raise ValueError(f"{name} must not exceed {max_length} characters")

    @staticmethod
    def _clean_detail(detail: Mapping[str, Any] | None) -> dict[str, Any]:
        if detail is None:
            return {}
        if not isinstance(detail, Mapping):
            raise TypeError("detail must be a mapping or None")

        cleaned: dict[str, Any] = {}
        for key, value in detail.items():
            if not isinstance(key, str) or not key:
                raise ValueError("detail keys must be non-empty strings")
            lowered = key.lower()
            if any(part in lowered for part in _FORBIDDEN_DETAIL_KEY_PARTS):
                raise ValueError(f"detail key is not allowed: {key}")
            cleaned[key] = value

        try:
            json.dumps(cleaned)
        except (TypeError, ValueError) as exc:
            raise ValueError("detail must be JSON serializable") from exc
        return cleaned
