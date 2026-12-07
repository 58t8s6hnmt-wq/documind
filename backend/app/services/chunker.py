"""文本切分：按句子边界累积成块，块之间保留重叠。

为什么不直接按固定字数硬切：
硬切会把一个完整论述拦腰截断，检索到的片段缺头少尾，模型答不准。
所以先按中文/英文句末标点断句，再累积到接近 chunk_size，超长单句才硬切。
"""

import re
from dataclasses import dataclass

from app.services.parser import ParsedSection

# 在句末标点之后断句（保留标点）
_SENTENCE_PATTERN = re.compile(r"(?<=[。！？!?；;…\n])")


@dataclass(slots=True)
class Chunk:
    """一个可独立检索的文本块。index 在整个文档内连续。"""

    text: str
    index: int
    page: int | None = None


def split_sections(
    sections: list[ParsedSection],
    chunk_size: int,
    chunk_overlap: int,
) -> list[Chunk]:
    """把解析结果切成块，跨 section 保持 index 连续、页码各自继承。"""
    chunks: list[Chunk] = []
    for section in sections:
        for piece in _split_text(section.text, chunk_size, chunk_overlap):
            chunks.append(Chunk(text=piece, index=len(chunks), page=section.page))
    return chunks


def _split_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    sentences = [s.strip() for s in _SENTENCE_PATTERN.split(text) if s.strip()]
    if not sentences:
        return []

    pieces: list[str] = []
    buffer: list[str] = []
    buffer_length = 0

    for sentence in sentences:
        # 单句就超过块大小（比如没有标点的长表格行），先硬切开
        if len(sentence) > chunk_size:
            if buffer:
                pieces.append("".join(buffer))
                buffer, buffer_length = [], 0
            pieces.extend(_hard_split(sentence, chunk_size, chunk_overlap))
            continue

        if buffer and buffer_length + len(sentence) > chunk_size:
            pieces.append("".join(buffer))
            buffer, buffer_length = _take_overlap(buffer, chunk_overlap)

        buffer.append(sentence)
        buffer_length += len(sentence)

    if buffer:
        pieces.append("".join(buffer))

    return [p.strip() for p in pieces if p.strip()]


def _take_overlap(buffer: list[str], chunk_overlap: int) -> tuple[list[str], int]:
    """从上一块尾部取若干整句作为重叠，保证语义不被切断。"""
    if chunk_overlap <= 0:
        return [], 0

    tail: list[str] = []
    length = 0
    for sentence in reversed(buffer):
        if length + len(sentence) > chunk_overlap:
            break
        tail.insert(0, sentence)
        length += len(sentence)
    return tail, length


def _hard_split(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """没有标点可依时的兜底：按字符窗滑动切分。"""
    step = max(chunk_size - chunk_overlap, 1)
    return [text[i : i + chunk_size] for i in range(0, len(text), step)]
