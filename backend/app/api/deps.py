"""公共依赖：数据库会话、当前登录用户、知识库归属校验。"""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.knowledge_base import KnowledgeBase
from app.models.user import User

# tokenUrl 指向登录接口，Swagger 上的 Authorize 按钮会调它拿 token
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

DbSession = Annotated[AsyncSession, Depends(get_db)]
TokenStr = Annotated[str, Depends(oauth2_scheme)]

CREDENTIALS_EXCEPTION = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="登录状态无效或已过期，请重新登录",
    headers={"WWW-Authenticate": "Bearer"},
)


async def get_current_user(db: DbSession, token: TokenStr) -> User:
    """从 Authorization 头解析 JWT，换取当前用户。"""
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        raise CREDENTIALS_EXCEPTION

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        raise CREDENTIALS_EXCEPTION

    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise CREDENTIALS_EXCEPTION
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="账号已被禁用"
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_owned_kb(kb_id: int, db: DbSession, current_user: User) -> KnowledgeBase:
    """按 id 取知识库并校验归属。

    不存在与不属于当前用户返回同一个 404，避免探测别人有哪些知识库。
    """
    kb = await db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == kb_id, KnowledgeBase.owner_id == current_user.id
        )
    )
    if kb is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="知识库不存在"
        )
    return kb
