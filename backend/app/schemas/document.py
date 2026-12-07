"""文档相关的响应模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.document import DocumentStatus
from app.schemas.common import TimestampMixin


class DocumentRead(TimestampMixin):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kb_id: int
    filename: str
    mime_type: str | None
    file_size: int
    status: DocumentStatus
    page_count: int
    chunk_count: int
    error_message: str | None
    created_at: datetime
    updated_at: datetime
