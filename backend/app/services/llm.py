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


def _friendly_error(status: int, body: str) -> str:
    """把上游 HTTP 状态翻译成用户能看懂、能自己处理的一句话。"""
    if status == 401:
        return "模型鉴权失败：API Key 无效或已失效，请检查 .env 里的 LLM_API_KEY"
    if status == 402:
        return "模型账户余额不足：请到 DeepSeek 开放平台充值后重试"
    if status == 403:
        return "模型接口拒绝访问：请确认 API Key 有该模型的调用权限"
    if status == 429:
        return "模型接口触发限流（429）：请求太频繁，请稍后再试"
    if status >= 500:
        return f"模型服务端异常（{status}）：稍后重试，或检查 LLM_BASE_URL 是否正确"
    return f"模型接口返回 {status}：{body[:200]}"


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

    try:
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT) as client:
            response = await client.post(_endpoint(), headers=_headers(), json=payload)
    except httpx.TimeoutException as exc:
        raise LLMError("模型接口响应超时：请检查网络，或调大 .env 里的 LLM_TIMEOUT") from exc
    except httpx.HTTPError as exc:
        raise LLMError(f"模型接口连接失败：{exc}") from exc

    if response.status_code != 200:
        raise LLMError(_friendly_error(response.status_code, response.text))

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

    try:
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT) as client:
            async with client.stream(
                "POST", _endpoint(), headers=_headers(), json=payload
            ) as response:
                if response.status_code != 200:
                    body = await response.aread()
                    raise LLMError(
                        _friendly_error(
                            response.status_code,
                            body[:200].decode("utf-8", "ignore"),
                        )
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
    except httpx.TimeoutException as exc:
        raise LLMError("模型接口响应超时：请检查网络，或调大 .env 里的 LLM_TIMEOUT") from exc
    except httpx.HTTPError as exc:
        raise LLMError(f"模型接口连接失败：{exc}") from exc
