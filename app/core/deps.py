from dataclasses import dataclass

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InvalidTokenError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.organization import (
    Membership,
    Organization,
    OrganizationRole,
)
from app.models.user import User
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.user_repository import UserRepository

oauth2_schema = OAuth2PasswordBearer(tokenUrl="/auth/login")


@dataclass(frozen=True, slots=True)
class OrganizationContext:
    """一次请求的多租户上下文。"""

    user: User
    membership: Membership
    organization: Organization
    role: OrganizationRole

    @property
    def tenant_key(self) -> str:
        return self.organization.tenant_key


async def get_current_user(
    token: str = Depends(oauth2_schema),
    session: AsyncSession = Depends(get_db),
) -> User:
    """从 Bearer token 解析当前用户，并拒绝已禁用的账号。

    这里同时做“token 合法”和“用户仍然存在且 is_active”两层检查，
    避免用户被禁用后旧 token 继续可用。
    """
    try:
        user_id = decode_access_token(token)
    except InvalidTokenError as error:
        raise HTTPException(
            status_code=401,
            detail=str(error),
            headers={"WWW-Authenticate": "Bearer"},
        ) from error

    user_repository = UserRepository(session)
    user: User | None = await user_repository.get_by_id(user_id)

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="认证失败",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def get_current_organization_context(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> OrganizationContext:
    """解析当前用户的默认组织与角色。"""
    membership = await OrganizationRepository(
        session
    ).get_default_membership(user.id)
    if membership is None:
        raise HTTPException(
            status_code=403,
            detail="用户不属于任何组织",
        )
    return OrganizationContext(
        user=user,
        membership=membership,
        organization=membership.organization,
        role=OrganizationRole(membership.role),
    )


def require_organization_role(
    *allowed_roles: OrganizationRole,
):
    """生成一个组织角色依赖；只有列出的角色能通过。

    返回值仍携带完整的 OrganizationContext，后续接口可直接拿 tenant_key。
    """
    async def check_role(
        context: OrganizationContext = Depends(
            get_current_organization_context
        ),
    ) -> OrganizationContext:
        if context.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail="权限不足",
            )
        return context

    return check_role


require_rag_viewer = require_organization_role(
    OrganizationRole.OWNER,
    OrganizationRole.ADMIN,
    OrganizationRole.MEMBER,
    OrganizationRole.VIEWER,
)
require_rag_member = require_organization_role(
    OrganizationRole.OWNER,
    OrganizationRole.ADMIN,
    OrganizationRole.MEMBER,
)
require_rag_admin = require_organization_role(
    OrganizationRole.OWNER,
    OrganizationRole.ADMIN,
)


def require_role(*allowed_role: str):
    """生成全局用户角色依赖（如 admin）；与组织内角色是两套概念。"""
    async def check_right(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_role:
            raise HTTPException(
                status_code=403,
                detail="权限不足",
            )
        return user

    return check_right


require_admin = require_role("admin")
