"""通用响应模型与序列化工具。"""

from datetime import datetime, timezone
from typing import Generic, TypeVar

from pydantic import BaseModel, Field, field_serializer

T = TypeVar("T")


def as_utc_iso(value: datetime | None) -> str | None:
    """数据库里是 naive 的 UTC 时间，序列化成带时区的 ISO 串。

    不带这一层的话，前端拿到 "2026-12-07T11:45:54" 会当成本地时间显示，
    实际比北京时间早 8 小时。
    """
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


class TimestampMixin(BaseModel):
    """给带 created_at / updated_at 的响应模型复用。"""

    @field_serializer("created_at", "updated_at", check_fields=False)
    def _serialize_timestamps(self, value: datetime | None) -> str | None:
        return as_utc_iso(value)


class Message(BaseModel):
    detail: str


class Page(BaseModel, Generic[T]):
    """分页响应。"""

    items: list[T]
    total: int = Field(description="符合条件的总条数")
    page: int = Field(description="当前页码，从 1 开始")
    size: int = Field(description="每页条数")
