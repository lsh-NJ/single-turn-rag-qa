"""多租户组织与成员模型（Week 19 Day 1）。

设计不变量：
- 每个 organization 有一个稳定的 `tenant_key`，RAG 表通过它隔离数据；
- 一个 user 可以在多个 organization 中拥有 membership；
- membership 的角色决定该用户在该组织内能做什么（RBAC 基础）；
- 角色是组织内的角色，不是系统级 `User.role`。
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    PrimaryKeyConstraint,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User


class OrganizationRole(str, Enum):
    """组织内角色。"""

    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


_ROLE_VALUES = ", ".join(f"'{role.value}'" for role in OrganizationRole)


class Organization(Base):
    """一个租户 / 工作空间。"""

    __tablename__ = "organizations"

    __table_args__ = (
        UniqueConstraint(
            "tenant_key",
            name="uq_organizations_tenant_key",
        ),
        CheckConstraint(
            "length(tenant_key) > 0",
            name="ck_organizations_tenant_key_nonempty",
        ),
        CheckConstraint(
            "length(name) > 0",
            name="ck_organizations_name_nonempty",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(always=True),
        primary_key=True,
    )
    tenant_key: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    memberships: Mapped[list[Membership]] = relationship(
        "Membership",
        back_populates="organization",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Membership(Base):
    """用户与组织的关系，以及用户在该组织中的角色。"""

    __tablename__ = "memberships"

    __table_args__ = (
        PrimaryKeyConstraint(
            "organization_id",
            "user_id",
            name="pk_memberships",
        ),
        CheckConstraint(
            f"role IN ({_ROLE_VALUES})",
            name="ck_memberships_role",
        ),
        Index("ix_memberships_user_id", "user_id"),
    )

    organization_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        server_default=OrganizationRole.MEMBER.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    organization: Mapped[Organization] = relationship(
        "Organization",
        back_populates="memberships",
    )
    user: Mapped[User] = relationship("User")
