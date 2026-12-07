"""ChromaDB 向量库封装。

一个知识库对应一个 collection（名字 kb_{id}），天然做到库间隔离：
删库直接删 collection，检索只在本库内召回，不会串味。
"""

from functools import lru_cache
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.core.config import settings
from app.services.chunker import Chunk


@lru_cache(maxsize=1)
def get_client() -> chromadb.ClientAPI:
    """持久化客户端。chromadb 内部有 SQLite + 索引文件，这里关掉遥测。"""
    return chromadb.PersistentClient(
        path=settings.CHROMA_DIR,
        settings=ChromaSettings(anonymized_telemetry=False, allow_reset=True),
    )


def _collection_name(kb_id: int) -> str:
    return f"kb_{kb_id}"


def _get_or_create(kb_id: int):
    return get_client().get_or_create_collection(
        name=_collection_name(kb_id),
        metadata={"hnsw:space": "cosine"},
    )


def add_chunks(
    kb_id: int,
    document_id: int,
    filename: str,
    chunks: list[Chunk],
    vectors: list[list[float]],
) -> None:
    """写入一个文档的全部块。id 用 doc{id}-c{index}，重复上传可覆盖。"""
    if not chunks:
        return

    collection = _get_or_create(kb_id)
    collection.add(
        ids=[f"doc{document_id}-c{chunk.index}" for chunk in chunks],
        documents=[chunk.text for chunk in chunks],
        embeddings=vectors,
        metadatas=[
            {
                "document_id": document_id,
                "chunk_index": chunk.index,
                "page": chunk.page or 0,
                "filename": filename,
            }
            for chunk in chunks
        ],
    )


def delete_document(kb_id: int, document_id: int) -> None:
    """删除某文档在向量库里的全部块。collection 不存在时静默跳过。"""
    try:
        collection = get_client().get_collection(_collection_name(kb_id))
    except Exception:
        return
    collection.delete(where={"document_id": document_id})


def drop_collection(kb_id: int) -> None:
    """删知识库时调用。"""
    try:
        get_client().delete_collection(_collection_name(kb_id))
    except Exception:
        return


def count_chunks(kb_id: int) -> int:
    try:
        collection = get_client().get_collection(_collection_name(kb_id))
    except Exception:
        return 0
    return collection.count()


def all_chunks(kb_id: int) -> list[dict[str, Any]]:
    """取出一个知识库的全部块，供 BM25 建索引使用。"""
    try:
        collection = get_client().get_collection(_collection_name(kb_id))
    except Exception:
        return []
    if collection.count() == 0:
        return []

    result = collection.get(include=["documents", "metadatas"])
    items: list[dict[str, Any]] = []
    for doc_id, text, meta in zip(
        result["ids"], result["documents"], result["metadatas"]
    ):
        items.append(
            {
                "id": doc_id,
                "text": text,
                "document_id": (meta or {}).get("document_id"),
                "chunk_index": (meta or {}).get("chunk_index"),
                "page": (meta or {}).get("page") or None,
                "filename": (meta or {}).get("filename"),
            }
        )
    return items


def query(kb_id: int, vector: list[float], top_k: int) -> list[dict[str, Any]]:
    """向量检索，返回按相似度排序的块（M3 会在这里与 BM25 做融合）。"""
    try:
        collection = get_client().get_collection(_collection_name(kb_id))
    except Exception:
        return []
    if collection.count() == 0:
        return []

    result = collection.query(
        query_embeddings=[vector],
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    hits: list[dict[str, Any]] = []
    for doc_id, text, meta, distance in zip(
        result["ids"][0],
        result["documents"][0],
        result["metadatas"][0],
        result["distances"][0],
    ):
        hits.append(
            {
                "id": doc_id,
                "text": text,
                "document_id": meta.get("document_id"),
                "chunk_index": meta.get("chunk_index"),
                "page": meta.get("page") or None,
                "filename": meta.get("filename"),
                # cosine 距离转相似度
                "score": 1.0 - float(distance),
            }
        )
    return hits
