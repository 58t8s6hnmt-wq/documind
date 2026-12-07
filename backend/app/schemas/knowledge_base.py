"""知识库相关的请求 / 响应模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import TimestampMixin


class KnowledgeBaseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100, description="知识库名称")
    description: str | None = Field(default=None, max_length=1000)


class KnowledgeBaseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=1000)


class KnowledgeBaseRead(TimestampMixin):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    owner_id: int
    document_count: int = 0
    created_at: datetime
    updated_at: datetime
