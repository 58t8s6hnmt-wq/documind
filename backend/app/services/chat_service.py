"""问答编排：检索 → 组装 Prompt → 调模型 → 回填引用编号。

关键在 Prompt 设计：明确「只能依据资料回答、找不到就说不知道」，
并给每段资料编号，让模型在结论后标 [1] [2]，前端据此渲染可点击的出处。
"""

import logging
from collections.abc import AsyncIterator
from typing import Any

from app.core.config import settings
from app.services import llm
from app.services.retrieval import hybrid_search

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是一个严谨的知识库问答助手，名字叫 DocuMind。

回答规则：
1. 只能依据用户提供的【资料】回答，绝不使用资料之外的知识，也不要靠常识补充。
2. 如果【资料】里找不到答案，直接回复「根据现有资料无法回答这个问题」，不要编造。
3. 每条结论后面用 [序号] 标注出处，序号对应资料编号；同一句话可标多个。
4. 用中文回答，简洁直接，不要复述问题，不要输出「根据资料」这类套话开场。"""

NO_CONTENT_ANSWER = "这个知识库里还没有已索引的内容，请先上传文档。"
NO_ANSWER = "根据现有资料无法回答这个问题。"


def build_context(hits: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """把检索结果拼成带编号的资料块，同时产出结构化的 sources。

    同一段文本可能被多个文档各自收录（重复上传、多版本并存），
    直接拼进去会让模型看到两遍相同内容、编号也被浪费，
    所以按正文去重后再编号，保证 [1] [2] 每条都是不同的段落。
    """
    blocks: list[str] = []
    sources: list[dict[str, Any]] = []
    seen: set[str] = set()

    for hit in hits:
        text = hit["text"].strip()
        if text in seen:
            continue
        seen.add(text)

        index = len(sources) + 1
        page = hit.get("page")
        location = f"第 {page} 页" if page else "无页码"
        blocks.append(f"[{index}] 来源：{hit.get('filename', '未知')}（{location}）\n{hit['text']}")
        sources.append(
            {
                "index": index,
                "filename": hit.get("filename"),
                "page": page,
                "text": hit["text"],
                "score": round(float(hit.get("rerank_score", 0.0)), 4),
                "matched_by": hit.get("sources", []),
            }
        )

    return "\n\n".join(blocks), sources


def _is_relevant(hits: list[dict[str, Any]]) -> bool:
    """资料里到底有没有相关内容。

    两个信号取或：词覆盖度（BM25 侧）与向量相似度（语义侧），
    单看一个容易漏——改写过的问法词覆盖低但语义近，专有名词问法则相反。
    """
    best_cover = max((hit.get("lexical_score", 0.0) for hit in hits), default=0.0)
    best_vector = max((hit.get("vector_score", 0.0) for hit in hits), default=0.0)
    return best_cover >= 0.15 or best_vector >= 0.35


def _build_messages(
    context: str,
    question: str,
    history: list[dict[str, str]] | None,
) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        # 只保留最近几轮，避免上下文膨胀
        messages.extend(history[-6:])
    messages.append(
        {
            "role": "user",
            "content": f"【资料】\n{context}\n\n【问题】\n{question}",
        }
    )
    return messages


async def stream_answer(
    kb_id: int,
    question: str,
    history: list[dict[str, str]] | None = None,
    top_k: int | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """流式问答。事件依次为 sources → delta... → done。"""
    hits = await hybrid_search(kb_id, question, top_k=top_k)

    if not hits:
        yield {"type": "sources", "items": []}
        yield {"type": "delta", "content": NO_CONTENT_ANSWER}
        yield {"type": "done"}
        return

    context, sources = build_context(hits)
    yield {"type": "sources", "items": sources}

    if not _is_relevant(hits):
        yield {"type": "delta", "content": NO_ANSWER}
        yield {"type": "done"}
        return

    messages = _build_messages(context, question, history)
    try:
        async for token in llm.stream_chat(messages):
            yield {"type": "delta", "content": token}
    except llm.LLMError as exc:
        logger.error("生成失败：%s", exc)
        yield {"type": "error", "message": "模型调用失败，请检查 .env 里的 LLM 配置"}
    yield {"type": "done"}


async def answer(
    kb_id: int,
    question: str,
    history: list[dict[str, str]] | None = None,
    top_k: int | None = None,
) -> dict[str, Any]:
    """非流式问答，便于测试与评测脚本调用。"""
    hits = await hybrid_search(kb_id, question, top_k=top_k)

    if not hits:
        return {"answer": NO_CONTENT_ANSWER, "sources": []}

    context, sources = build_context(hits)
    if not _is_relevant(hits):
        return {"answer": NO_ANSWER, "sources": sources}

    messages = _build_messages(context, question, history)
    text = await llm.complete(messages)
    return {"answer": text, "sources": sources}
