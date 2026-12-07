"""DocuMind 应用入口。

启动：cd backend && uvicorn app.main:app --reload --port 8000
文档：http://127.0.0.1:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine
from app import models  # noqa: F401  必须导入，否则建表时 metadata 里没有模型


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动时建表，关闭时释放连接池。

    开发阶段用 create_all 足够；进入生产再引入 Alembic 做迁移。
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version="0.2.0",
    description="知识库智能问答系统：上传文档 → 切分索引 → 检索增强生成。",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/api/health", tags=["system"], summary="健康检查")
def health() -> dict:
    return {"status": "ok", "app": settings.APP_NAME, "version": app.version}
