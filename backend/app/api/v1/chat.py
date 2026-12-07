"""问答接口：一次性返回与 SSE 流式两种。"""

import json
import logging

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, DbSession, get_owned_kb
from app.core.config import settings
from app.schemas.chat import ChatRequest, ChatResponse
from app.services import llm
from app.services.chat_service import answer, stream_answer
from app.services.retrieval import invalidate_index

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/knowledge-bases", tags=["问答"])


@router.post(
    "/{kb_id}/chat",
    response_model=ChatResponse,
    summary="知识库问答（一次性返回）",
)
async def chat(
    payload: ChatRequest,
    db: DbSession,
    current_user: CurrentUser,
    kb_id: int,
) -> ChatResponse:
    await get_owned_kb(kb_id, db, current_user)
    if not settings.LLM_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="尚未配置 LLM_API_KEY，请在 .env 中填写后重启服务",
        )

    history = (
        [message.model_dump() for message in payload.history]
        if payload.history
        else None
    )
    try:
        result = await answer(kb_id, payload.question, history, payload.top_k)
    except llm.LLMError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc

    return ChatResponse(**result)


@router.post(
    "/{kb_id}/chat/stream",
    summary="知识库问答（SSE 流式）",
    response_class=StreamingResponse,
)
async def chat_stream(
    payload: ChatRequest,
    db: DbSession,
    current_user: CurrentUser,
    kb_id: int,
) -> StreamingResponse:
    """事件类型：sources（引用列表）→ delta（文本增量）→ done（结束）。

    每条事件是 `data: {json}` 一行，前端按 SSE 规范逐条解析即可。
    """
    await get_owned_kb(kb_id, db, current_user)
    if not settings.LLM_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="尚未配置 LLM_API_KEY，请在 .env 中填写后重启服务",
        )

    history = (
        [message.model_dump() for message in payload.history]
        if payload.history
        else None
    )

    async def event_generator():
        try:
            async for event in stream_answer(
                kb_id, payload.question, history, payload.top_k
            ):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except Exception:  # 流已经开始，只能把错误信息推给前端
            logger.exception("流式问答异常")
            error = {"type": "error", "message": "服务端处理失败，请稍后重试"}
            yield f"data: {json.dumps(error, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            # 关掉 Nginx 缓冲，否则流式会被攒成一次性返回
            "X-Accel-Buffering": "no",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


@router.post(
    "/{kb_id}/reindex",
    summary="重建知识库的 BM25 索引",
)
async def reindex(
    db: DbSession,
    current_user: CurrentUser,
    kb_id: int,
) -> dict:
    """文档增删后索引会自动失效；这里提供手动重建入口，便于排查。"""
    await get_owned_kb(kb_id, db, current_user)
    invalidate_index(kb_id)
    return {"detail": "索引已失效，下次查询时自动重建"}
