"""文档处理流水线：解析 → 切分 → 向量化 → 入库。

这段逻辑跑在后台任务里，不阻塞上传请求。
其中解析、切分、推理都是 CPU 密集操作，用 asyncio.to_thread 丢到线程池，
否则会把事件循环卡住，其他请求全部排队。
"""

import asyncio
import logging
from pathlib import Path

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.document import Document, DocumentStatus
from app.services import vector_store
from app.services.chunker import split_sections
from app.services.embedding import embed_documents
from app.services.parser import parse_file

logger = logging.getLogger(__name__)


async def process_document(document_id: int) -> None:
    """完整处理一份文档，状态推进：pending → parsing → indexed / failed。"""
    async with AsyncSessionLocal() as db:
        document = await db.get(Document, document_id)
        if document is None:
            logger.warning("文档 %s 不存在，跳过处理", document_id)
            return

        document.status = DocumentStatus.PARSING
        document.error_message = None
        await db.commit()

        try:
            sections = await asyncio.to_thread(parse_file, Path(document.stored_path))
            chunks = await asyncio.to_thread(
                split_sections,
                sections,
                settings.CHUNK_SIZE,
                settings.CHUNK_OVERLAP,
            )
            if not chunks:
                raise ValueError("切分后没有产生任何内容")

            vectors = await asyncio.to_thread(
                embed_documents, [chunk.text for chunk in chunks]
            )
            await asyncio.to_thread(
                vector_store.add_chunks,
                document.kb_id,
                document.id,
                document.filename,
                chunks,
                vectors,
            )

            # PDF 的 page_count 取实际出现的最大页码，其他格式没有页码记 0
            pages = {chunk.page for chunk in chunks if chunk.page}
            document.page_count = max(pages) if pages else 0
            document.chunk_count = len(chunks)
            document.status = DocumentStatus.INDEXED
            logger.info(
                "文档 %s 处理完成：%s 块，%s 页", document.id, len(chunks), document.page_count
            )
        except Exception as exc:  # 任何失败都要落库，前端才能看到原因
            logger.exception("文档 %s 处理失败", document_id)
            document.status = DocumentStatus.FAILED
            document.error_message = str(exc)[:1000]

        await db.commit()


async def remove_document_vectors(kb_id: int, document_id: int) -> None:
    """只清理向量。

    重新解析时用这个——源文件必须保留，否则重建索引时无文件可读。
    """
    await asyncio.to_thread(vector_store.delete_document, kb_id, document_id)


async def remove_stored_file(stored_path: str) -> None:
    """删除磁盘上的原始文件。只在彻底删除文档时调用。"""
    path = Path(stored_path)
    if not path.exists():
        return
    try:
        await asyncio.to_thread(path.unlink)
    except OSError:
        logger.warning("删除文件失败：%s", path)
