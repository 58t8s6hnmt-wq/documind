"""问答相关的请求 / 响应模型。"""

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000, description="用户问题")
    top_k: int | None = Field(
        default=None, ge=1, le=20, description="送进模型的片段数，默认取配置值"
    )
    history: list[ChatMessage] | None = Field(
        default=None, description="多轮对话历史，最多取最近 6 条"
    )


class Source(BaseModel):
    index: int = Field(description="资料编号，对应答案里的 [1] [2]")
    filename: str | None
    page: int | None
    text: str
    score: float = Field(description="精排分数")
    matched_by: list[str] = Field(
        default_factory=list, description="被哪路召回命中：vector / bm25"
    )


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
