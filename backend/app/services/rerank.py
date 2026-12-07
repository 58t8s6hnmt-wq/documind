"""重排序。

背景：本地网络的模型下载速度只有 ~40 KB/s，1.1 GB 的 bge-reranker
需要 7 小时以上，因此默认不用神经 cross-encoder，而是提供两种可切换策略：

- lexical：词覆盖度重排。看问题里的关键词在候选片段中出现多少，
  零成本、可解释，对中文专有名词类问题效果明显；
- llm：让大模型给每个候选打 0~10 分。更准，但每次问答多一次 API 调用。

配置项 RERANK_MODE 控制，默认 lexical。
"""

import json
import logging
from typing import Any

from app.core.config import settings
from app.services.bm25_index import tokenize

logger = logging.getLogger(__name__)


def lexical_score(query: str, text: str) -> float:
    """查询词在候选片段中的覆盖率，0~1。"""
    query_tokens = set(tokenize(query))
    if not query_tokens:
        return 0.0
    text_tokens = set(tokenize(text))
    return len(query_tokens & text_tokens) / len(query_tokens)


def _normalize(values: list[float]) -> list[float]:
    top = max(values) if values else 0.0
    if top <= 0:
        return [0.0 for _ in values]
    return [value / top for value in values]


def rerank_lexical(
    query: str, hits: list[dict[str, Any]], top_k: int
) -> list[dict[str, Any]]:
    """把 RRF 融合分与词覆盖度加权，重排后取 top_k。"""
    if not hits:
        return []

    rrf_norm = _normalize([hit.get("rrf_score", 0.0) for hit in hits])
    for hit, normalized in zip(hits, rrf_norm):
        coverage = lexical_score(query, hit["text"])
        # 保留词覆盖度原文，供相关性判定使用（rerank_score 是加权后的混合分）
        hit["lexical_score"] = round(coverage, 4)
        hit["rerank_score"] = round(0.35 * normalized + 0.65 * coverage, 4)

    hits.sort(key=lambda hit: hit["rerank_score"], reverse=True)
    return hits[:top_k]


async def rerank_with_llm(
    query: str, hits: list[dict[str, Any]], top_k: int
) -> list[dict[str, Any]]:
    """让大模型给候选片段打分。失败时自动退回 lexical，保证问答不中断。"""
    from app.services.llm import complete  # 延迟导入，避免循环依赖

    if not hits:
        return []

    numbered = "\n\n".join(
        f"[{index}] {hit['text'][:400]}" for index, hit in enumerate(hits, start=1)
    )
    prompt = (
        "你在给检索结果打分。请判断每个片段对回答问题的帮助程度，打 0~10 分。\n"
        "只输出 JSON 数组，格式：[{\"index\": 1, \"score\": 8}, ...]，不要任何解释。\n\n"
        f"问题：{query}\n\n候选片段：\n{numbered}"
    )

    try:
        raw = await complete(
            [{"role": "user", "content": prompt}], temperature=0.0, max_tokens=512
        )
        scores = json.loads(raw.strip().strip("`").removeprefix("json"))
        mapping = {
            int(item["index"]): float(item["score"]) for item in scores if item.get("index")
        }
    except Exception:
        logger.warning("LLM 重排失败，退回词覆盖度策略", exc_info=True)
        return rerank_lexical(query, hits, top_k)

    for index, hit in enumerate(hits, start=1):
        hit["lexical_score"] = round(lexical_score(query, hit["text"]), 4)
        hit["rerank_score"] = round(mapping.get(index, 0.0) / 10.0, 4)

    hits.sort(key=lambda hit: hit["rerank_score"], reverse=True)
    return hits[:top_k]


async def rerank(
    query: str, hits: list[dict[str, Any]], top_k: int
) -> list[dict[str, Any]]:
    """按配置选择重排策略。"""
    mode = (settings.RERANK_MODE or "lexical").lower()
    if mode == "none":
        return hits[:top_k]
    if mode == "llm":
        return await rerank_with_llm(query, hits, top_k)
    return rerank_lexical(query, hits, top_k)
