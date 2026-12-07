"""密码哈希与 JWT 的签发、校验。

这里刻意不使用 passlib —— 它和 bcrypt 4/5 版本存在兼容性问题。
直接用 bcrypt 与 PyJWT 两个底层库，行为透明、依赖少。
"""

from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.core.config import settings

# bcrypt 只处理前 72 字节，超出部分会被静默截断（5.x 直接报错），
# 因此在 schema 层把密码长度限制在 8~64 位，从入口就避开这个问题。
BCRYPT_MAX_BYTES = 72


def hash_password(raw_password: str) -> str:
    """把明文密码转成 bcrypt 哈希串。"""
    payload = raw_password.encode("utf-8")
    if len(payload) > BCRYPT_MAX_BYTES:
        raise ValueError(f"密码超过 {BCRYPT_MAX_BYTES} 字节上限")
    return bcrypt.hashpw(payload, bcrypt.gensalt()).decode("utf-8")


def verify_password(raw_password: str, hashed_password: str) -> bool:
    """校验明文密码与哈希是否匹配，格式异常时返回 False 而不是抛错。"""
    try:
        return bcrypt.checkpw(
            raw_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


def create_access_token(
    subject: str | int,
    expires_minutes: int | None = None,
) -> str:
    """签发访问令牌。subject 通常放用户 id。"""
    expire_minutes = expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(subject),
        "iat": now,
        "exp": now + timedelta(minutes=expire_minutes),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any] | None:
    """解析令牌，失败（过期/签名不对/格式错）统一返回 None。"""
    try:
        return jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
    except jwt.PyJWTError:
        return None
