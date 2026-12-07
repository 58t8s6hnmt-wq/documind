"""混合检索：向量 + BM25 双路召回，RRF 融合，再精排。

RRF（Reciprocal Rank Fusion）：
    score = Σ 1 / (k + rank)
只看排名不看原始分数，因此不用担心「向量相似度在 0~1、BM25 分数无上界」
这种量纲不一致的问题，比人工加权求和稳得多。k 一般取 60。
"""

import asyncio
from typing import Any

from app.core.config import settings
from app.services import bm25_index, vector_store
from app.services.embedding import embed_query
from app.services.rerank import rerank


def rrf_fuse(
    vector_hits: list[dict[str, Any]],
    bm25_hits: list[dict[str, Any]],
    k: int = 60,
) -> list[dict[str, Any]]:
    """把两路召回按块 id 合并，累加 RRF 分数。"""
    merged: dict[str, dict[str, Any]] = {}

    for hits, source in ((vector_hits, "vector"), (bm25_hits, "bm25")):
        for rank, hit in enumerate(hits, start=1):
            chunk_id = hit["id"]
            entry = merged.setdefault(
                chunk_id,
                {
                    **hit,
                    "rrf_score": 0.0,
                    "sources": [],
                    # 语义相似度单独留存：RRF 只看排名不看分数，
                    # 但判断「资料里到底有没有答案」还得靠原始相似度。
                    "vector_score": 0.0,
                },
            )
            entry["rrf_score"] += 1.0 / (k + rank)
            entry["sources"].append(source)
            if source == "vector":
                entry["vector_score"] = round(float(hit.get("score", 0.0)), 4)

    fused = sorted(merged.values(), key=lambda item: item["rrf_score"], reverse=True)
    for item in fused:
        item["rrf_score"] = round(item["rrf_score"], 6)
    return fused


async def hybrid_search(
    kb_id: int,
    question: str,
    top_n: int | None = None,
    top_k: int | None = None,
) -> list[dict[str, Any]]:
    """完整检索链路：语义 + 关键词 → RRF → 精排。"""
    top_n = top_n or settings.RETRIEVE_TOP_N
    top_k = top_k or settings.RERANK_TOP_K

    # 向量化与 BM25 都是 CPU/同步操作，丢线程池避免卡住事件循环
    vector = await asyncio.to_thread(embed_query, question)
    vector_hits = await asyncio.to_thread(vector_store.query, kb_id, vector, top_n)
    bm25_hits = await asyncio.to_thread(bm25_index.search, kb_id, question, top_n)

    fused = rrf_fuse(vector_hits, bm25_hits, settings.RRF_K)
    return await rerank(question, fused, top_k)


def invalidate_index(kb_id: int) -> None:
    """文档变化后清掉 BM25 缓存。向量库由写入方直接更新，无需失效。"""
    bm25_index.invalidate(kb_id)
