"""BM25 关键词索引（进程内缓存）。

为什么还要 BM25：向量检索擅长「意思相近但说法不同」，
但遇到 CRC、BCNF、IPv4 这类专有名词和编号时容易被语义空间稀释。
BM25 靠词频与逆文档频率打分，专有名词命中非常准。两路召回互补。

索引不落盘：直接从向量库里取出全部块现建，进程内缓存。
文档增删时调用 invalidate 失效，下次查询重建。
"""

import threading
from typing import Any

import jieba
from rank_bm25 import BM25Okapi

from app.services import vector_store

# kb_id -> (BM25 模型, 对应的块列表)
_cache: dict[int, tuple[BM25Okapi, list[dict[str, Any]]]] = {}
_lock = threading.Lock()


def tokenize(text: str) -> list[str]:
    """中文用 jieba 分词，英文和数字原样保留，去掉空白。"""
    return [token for token in jieba.lcut(text) if token.strip()]


def _build(kb_id: int) -> tuple[BM25Okapi | None, list[dict[str, Any]]]:
    chunks = vector_store.all_chunks(kb_id)
    if not chunks:
        return None, []

    corpus = [tokenize(chunk["text"]) for chunk in chunks]
    # 全部块都分词为空时 BM25 会除零，直接退化为不可用
    if not any(corpus):
        return None, chunks
    return BM25Okapi(corpus), chunks


def get_index(kb_id: int) -> tuple[BM25Okapi | None, list[dict[str, Any]]]:
    """取索引，没有就现建一份。重建是 CPU 操作，调用方应放到线程池。"""
    with _lock:
        cached = _cache.get(kb_id)
        if cached is not None:
            return cached

    index, chunks = _build(kb_id)
    with _lock:
        _cache[kb_id] = (index, chunks)
    return index, chunks


def invalidate(kb_id: int) -> None:
    """文档增删改后调用，让下次查询重建索引。"""
    with _lock:
        _cache.pop(kb_id, None)


def search(kb_id: int, query: str, top_k: int) -> list[dict[str, Any]]:
    """关键词检索，返回带 bm25_score 的块列表，已按分数降序。"""
    index, chunks = get_index(kb_id)
    if index is None or not chunks:
        return []

    query_tokens = tokenize(query)
    if not query_tokens:
        return []

    scores = index.get_scores(query_tokens)
    ranked = sorted(
        zip(chunks, scores), key=lambda pair: pair[1], reverse=True
    )[:top_k]

    hits: list[dict[str, Any]] = []
    for chunk, score in ranked:
        if score <= 0:
            continue
        hits.append({**chunk, "score": float(score)})
    return hits
