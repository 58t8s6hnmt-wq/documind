"""全局配置：所有可调参数集中在这里，通过 .env 覆盖。"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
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
    RETRIEVE_TOP_N: int = 20
    RERANK_TOP_K: int = 8


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
