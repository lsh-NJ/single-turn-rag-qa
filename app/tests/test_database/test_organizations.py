"""Week 19 Day 1：组织与成员模型验收。"""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db.session import AsyncSessionFactory
from app.models.organization import (
    Membership,
    Organization,
    OrganizationRole,
)
from app.models.user import User


async def _create_user(username: str) -> User:
    async with AsyncSessionFactory() as session:
        user = User(
            username=username,
            password_hash="test-password-hash",
            role="user",
        )
        session.add(user)
        await session.commit()
        return user


async def test_organization_and_membership_orm_roundtrip(fresh_schema) -> None:
    user = await _create_user("org-owner")

    async with AsyncSessionFactory() as session:
        organization = Organization(
            tenant_key=f"user:{user.id}",
            name="个人知识库",
        )
        session.add(organization)
        await session.flush()
        membership = Membership(
            organization_id=organization.id,
            user_id=user.id,
            role=OrganizationRole.OWNER.value,
        )
        session.add(membership)
        await session.commit()
        organization_id = organization.id

    async with AsyncSessionFactory() as session:
        stored = await session.get(Organization, organization_id)
        assert stored is not None
        assert stored.tenant_key == f"user:{user.id}"
        assert stored.name == "个人知识库"

        result = await session.execute(
            select(Membership).where(Membership.organization_id == organization_id)
        )
        membership = result.scalar_one()
        assert membership.user_id == user.id
        assert membership.role == "owner"


async def test_organization_tenant_key_is_unique(fresh_schema) -> None:
    user = await _create_user("org-unique")

    async with AsyncSessionFactory() as session:
        session.add_all(
            [
                Organization(tenant_key=f"user:{user.id}", name="A"),
                Organization(tenant_key=f"user:{user.id}", name="B"),
            ]
        )
        with pytest.raises(IntegrityError):
            await session.commit()


async def test_membership_role_check_rejects_invalid_role(fresh_schema) -> None:
    user = await _create_user("org-invalid-role")

    async with AsyncSessionFactory() as session:
        organization = Organization(
            tenant_key=f"user:{user.id}",
            name="组织",
        )
        session.add(organization)
        await session.flush()
        session.add(
            Membership(
                organization_id=organization.id,
                user_id=user.id,
                role="superuser",
            )
        )
        with pytest.raises(IntegrityError):
            await session.commit()
