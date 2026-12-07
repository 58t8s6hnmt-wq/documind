"""Embedding 服务：本地 fastembed 推理。

模型只在进程内加载一次（lru_cache），之后复用。
首次运行会从 HuggingFace 拉模型，国内直连不通，默认走 hf-mirror 镜像；
想换源改环境变量 HF_ENDPOINT 即可。
"""

import os
from functools import lru_cache

# 必须在导入 fastembed / huggingface_hub 之前设置，否则不生效
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

from fastembed import TextEmbedding  # noqa: E402

from app.core.config import settings  # noqa: E402

# bge 系列在检索任务上建议给查询加前缀，文档侧不加
QUERY_PREFIX = "为这个句子生成表示以用于检索相关文章："


@lru_cache(maxsize=1)
def get_embedder() -> TextEmbedding:
    """进程级单例。加载一次约 1~3 秒，之后每次推理只花几十毫秒。"""
    return TextEmbedding(model_name=settings.EMBEDDING_MODEL)


def embed_documents(texts: list[str]) -> list[list[float]]:
    """把文档块转成向量。"""
    if not texts:
        return []
    embedder = get_embedder()
    vectors = embedder.embed(texts, batch_size=settings.EMBEDDING_BATCH_SIZE)
    return [vector.tolist() for vector in vectors]


def embed_query(text: str) -> list[float]:
    """把用户问题转成向量，bge 模型需要加检索前缀。"""
    embedder = get_embedder()
    vector = next(iter(embedder.embed([QUERY_PREFIX + text])))
    return vector.tolist()
