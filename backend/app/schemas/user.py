"""用户相关的请求 / 响应模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.common import TimestampMixin


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50, description="用户名，3~50 位")
    email: EmailStr = Field(description="邮箱，需唯一")
    password: str = Field(
        min_length=8,
        max_length=64,
        description="密码，8~64 位（bcrypt 上限 72 字节）",
    )


class UserLogin(BaseModel):
    username: str
    password: str


class UserRead(TimestampMixin):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr
    is_active: bool
    created_at: datetime


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=8, max_length=64)
