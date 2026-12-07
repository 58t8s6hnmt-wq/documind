"""认证相关的响应模型。"""

from pydantic import BaseModel, Field


class Token(BaseModel):
    access_token: str = Field(description="JWT 访问令牌")
    token_type: str = Field(default="bearer")
    expires_in: int = Field(description="有效期，单位秒")


class TokenPayload(BaseModel):
    sub: str | None = None
