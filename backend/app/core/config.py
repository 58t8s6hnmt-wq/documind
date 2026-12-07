"""全局配置：所有可调参数集中在这里，通过 .env 覆盖。"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py → backend/app → backend → 项目根
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_PROJECT_ROOT = _BACKEND_DIR.parent

# 同时支持根目录和 backend/ 下的 .env：
# uvicorn 通常在 backend/ 里启动，而 .env.example 放在项目根，
# 只写相对路径 ".env" 会找不到文件，导致 API key 静默为空。
# 后面列出的路径优先级更高。
ENV_FILES = (_PROJECT_ROOT / ".env", _BACKEND_DIR / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "DocuMind"
    DEBUG: bool = True

    # 数据库
    DATABASE_URL: str = "sqlite+aiosqlite:///./documind.db"

    # 跨域
    CORS_ORIGINS: list[str] = ["http://localhost:5173"]

    # 认证
    SECRET_KEY: str = "dev-secret-change-me-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 天

    # 大模型
    LLM_BASE_URL: str = "https://api.deepseek.com/v1"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "deepseek-chat"
    LLM_TEMPERATURE: float = 0.3

    # Embedding
    EMBEDDING_PROVIDER: str = "fastembed"  # fastembed | openai
    EMBEDDING_MODEL: str = "BAAI/bge-small-zh-v1.5"
    EMBEDDING_BATCH_SIZE: int = 32

    # 文件存储与上传限制
    UPLOAD_DIR: str = "./storage"
    MAX_UPLOAD_MB: int = 20
    # 向量库落盘位置
    CHROMA_DIR: str = "./chroma_data"

    # 检索参数
    CHUNK_SIZE: int = 500
    CHUNK_OVERLAP: int = 80
    RETRIEVE_TOP_N: int = 20      # 每路召回的候选数
    RERANK_TOP_K: int = 8         # 精排后送进大模型的片段数
    RRF_K: int = 60               # RRF 融合的平滑常数
    MIN_SCORE: float = 0.12       # 精排分数低于此值判定为「资料里没有」

    # 重排策略：none（只用 RRF） | lexical（词覆盖度，默认） | llm（调模型打分）
    RERANK_MODE: str = "lexical"

    # 大模型生成参数
    LLM_MAX_TOKENS: int = 1024
    LLM_TIMEOUT: int = 120


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
