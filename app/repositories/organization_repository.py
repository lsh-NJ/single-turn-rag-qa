"""组织与成员仓库（Week 19 Day 2）。

当前阶段还没有“切换 active organization”的接口，因此默认取用户最早加入的
组织作为默认上下文；后续可扩展为显式 active organization。
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.organization import (
    Membership,
    Organization,
    OrganizationRole,
)
from app.models.user import User


class OrganizationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_personal_organization(self, user: User) -> Membership:
        """为新用户创建个人组织，并把用户设为 owner。"""
        organization = Organization(
            tenant_key=f"user:{user.id}",
            name=f"{user.username} 的个人知识库",
        )
        self._session.add(organization)
        await self._session.flush()

        membership = Membership(
            organization_id=organization.id,
            user_id=user.id,
            role=OrganizationRole.OWNER.value,
        )
        self._session.add(membership)
        await self._session.flush()
        return membership

    async def get_default_membership(self, user_id: int) -> Membership | None:
        """返回用户最早加入的组织 membership，并预加载 organization。"""
        statement = (
            select(Membership)
            .options(joinedload(Membership.organization))
            .where(Membership.user_id == user_id)
            .order_by(Membership.organization_id)
            .limit(1)
        )
        result = await self._session.execute(statement)
        return result.scalar_one_or_none()
