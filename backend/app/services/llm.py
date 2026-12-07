"""大模型客户端：任意 OpenAI 兼容接口（DeepSeek / 通义 / 本地 Ollama）。

只依赖 httpx，不引入 openai SDK，少一层抽象、出问题好排查。
"""

import json
import logging
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """模型调用失败，上层据此给出友好提示。"""


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.LLM_API_KEY}",
        "Content-Type": "application/json",
    }


def _endpoint() -> str:
    return f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions"


async def complete(
    messages: list[dict[str, str]],
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> str:
    """非流式调用，返回完整文本。"""
    payload: dict[str, Any] = {
        "model": settings.LLM_MODEL,
        "messages": messages,
        "temperature": settings.LLM_TEMPERATURE if temperature is None else temperature,
        "max_tokens": max_tokens or settings.LLM_MAX_TOKENS,
        "stream": False,
    }

    async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT) as client:
        response = await client.post(_endpoint(), headers=_headers(), json=payload)

    if response.status_code != 200:
        raise LLMError(f"模型接口返回 {response.status_code}：{response.text[:200]}")

    data = response.json()
    return data["choices"][0]["message"]["content"]


async def stream_chat(
    messages: list[dict[str, str]],
    temperature: float | None = None,
) -> AsyncIterator[str]:
    """流式调用，逐段产出文本增量。"""
    payload: dict[str, Any] = {
        "model": settings.LLM_MODEL,
        "messages": messages,
        "temperature": settings.LLM_TEMPERATURE if temperature is None else temperature,
        "max_tokens": settings.LLM_MAX_TOKENS,
        "stream": True,
    }

    async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT) as client:
        async with client.stream(
            "POST", _endpoint(), headers=_headers(), json=payload
        ) as response:
            if response.status_code != 200:
                body = await response.aread()
                raise LLMError(
                    f"模型接口返回 {response.status_code}：{body[:200].decode('utf-8', 'ignore')}"
                )

            async for line in response.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    continue
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                delta = choices[0].get("delta") or {}
                content = delta.get("content")
                if content:
                    yield content
