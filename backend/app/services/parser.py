"""文档解析：把 PDF / DOCX / Markdown / TXT 转成带页码的纯文本分节。

设计要点：
- 统一返回 ParsedSection 列表，后续切分逻辑不用关心文件类型；
- PDF 保留页码，其他格式没有真正的「页」概念，page 置 None；
- 扫描版 PDF（图片）没有文字层，这里不做 OCR，上层会判定为空并报错。
"""

from dataclasses import dataclass
from pathlib import Path

# 允许上传的扩展名，接口层也用它做校验
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".md", ".txt", ".markdown"}


class UnsupportedFileType(ValueError):
    """扩展名不在支持范围内。"""


class EmptyDocument(ValueError):
    """解析后没有任何文本，通常是扫描版 PDF 或空文件。"""


@dataclass(slots=True)
class ParsedSection:
    """一段连续文本。page 为该段所属页码，无页码概念时为 None。"""

    text: str
    page: int | None = None


def parse_file(path: Path) -> list[ParsedSection]:
    """按扩展名分发到对应解析器。"""
    extension = path.suffix.lower()
    if extension == ".pdf":
        sections = _parse_pdf(path)
    elif extension == ".docx":
        sections = _parse_docx(path)
    elif extension in {".md", ".txt", ".markdown"}:
        sections = _parse_plain_text(path)
    else:
        raise UnsupportedFileType(f"不支持的文件类型：{extension}")

    sections = [s for s in sections if s.text.strip()]
    if not sections:
        raise EmptyDocument("文档中没有提取到任何文本，可能是扫描件或空文件")
    return sections


def _parse_pdf(path: Path) -> list[ParsedSection]:
    import pymupdf  # 延迟导入，避免未装依赖时拖慢启动

    sections: list[ParsedSection] = []
    with pymupdf.open(path) as document:
        for page_number, page in enumerate(document, start=1):
            text = page.get_text("text").strip()
            if text:
                sections.append(ParsedSection(text=text, page=page_number))
    return sections


def _parse_docx(path: Path) -> list[ParsedSection]:
    from docx import Document as DocxDocument

    document = DocxDocument(str(path))

    parts: list[str] = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    # Word 里的表格往往是关键信息，把每行用 | 拼起来一并入库
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))

    if not parts:
        return []
    return [ParsedSection(text="\n".join(parts), page=None)]


def _parse_plain_text(path: Path) -> list[ParsedSection]:
    raw = path.read_bytes()
    for encoding in ("utf-8", "gb18030", "utf-16"):
        try:
            return [ParsedSection(text=raw.decode(encoding), page=None)]
        except UnicodeDecodeError:
            continue
    # 实在解不出来就忽略坏字节，总比整份文档失败好
    return [ParsedSection(text=raw.decode("utf-8", errors="ignore"), page=None)]
