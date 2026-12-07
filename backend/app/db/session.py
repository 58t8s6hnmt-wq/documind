"""数据库引擎与会话工厂。

开发环境用 SQLite + aiosqlite，换成 PostgreSQL 只需改 .env 里的 DATABASE_URL，
代码不用动（驱动换成 asyncpg 即可）。
"""

from collections.abc import AsyncGenerator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,  # 想看 SQL 就改成 True
    future=True,
)


# SQLite 默认不校验外键约束，这里对每条连接显式打开，
# 让 ondelete="CASCADE" 能真正生效；换成 PostgreSQL 时这段自动跳过。
@event.listens_for(engine.sync_engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    if engine.dialect.name != "sqlite":
        return
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,  # 提交后对象仍可读，避免响应序列化时触发额外查询
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI 依赖：每个请求一个会话，请求结束自动关闭。"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
