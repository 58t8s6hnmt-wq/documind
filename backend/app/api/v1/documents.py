"""文档上传与管理。上传后解析入库走后台任务，接口立即返回。"""

import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, get_owned_kb
from app.core.config import settings
from app.models.document import Document, DocumentStatus
from app.schemas.common import Message, Page
from app.schemas.document import DocumentRead
from app.services.document_service import (
    process_document,
    remove_document_vectors,
    remove_stored_file,
)
from app.services.parser import SUPPORTED_EXTENSIONS

router = APIRouter(prefix="/knowledge-bases", tags=["文档"])


async def _get_document(db: DbSession, kb_id: int, document_id: int) -> Document:
    document = await db.scalar(
        select(Document).where(Document.id == document_id, Document.kb_id == kb_id)
    )
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="文档不存在"
        )
    return document


@router.post(
    "/{kb_id}/documents",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED,
    summary="上传文档",
)
async def upload_document(
    db: DbSession,
    background: BackgroundTasks,
    current_user: CurrentUser,
    kb_id: int,
    file: UploadFile = File(..., description="支持 PDF / DOCX / Markdown / TXT"),
) -> Document:
    """文件落盘后立刻返回，解析与建索引在后台进行，前端轮询 status 即可。"""
    await get_owned_kb(kb_id, db, current_user)

    original_name = Path(file.filename or "").name
    extension = Path(original_name).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件类型 {extension or '(无扩展名)'}，"
            f"仅支持：{'、'.join(sorted(SUPPORTED_EXTENSIONS))}",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="文件内容为空"
        )

    size_limit = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > size_limit:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"文件超过 {settings.MAX_UPLOAD_MB} MB 上限",
        )

    target_dir = Path(settings.UPLOAD_DIR) / str(kb_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    # 用 uuid 做文件名，避免中文名、重名、路径穿越等问题
    stored_path = target_dir / f"{uuid.uuid4().hex}{extension}"
    stored_path.write_bytes(content)

    document = Document(
        kb_id=kb_id,
        filename=original_name,
        stored_path=str(stored_path),
        mime_type=file.content_type,
        file_size=len(content),
        status=DocumentStatus.PENDING,
    )
    db.add(document)
    await db.commit()
    await db.refresh(document)

    background.add_task(process_document, document.id)
    return document


@router.get(
    "/{kb_id}/documents",
    response_model=Page[DocumentRead],
    summary="知识库下的文档列表",
)
async def list_documents(
    db: DbSession,
    current_user: CurrentUser,
    kb_id: int,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
) -> Page[DocumentRead]:
    await get_owned_kb(kb_id, db, current_user)

    total = await db.scalar(
        select(func.count()).select_from(Document).where(Document.kb_id == kb_id)
    ) or 0

    rows = await db.scalars(
        select(Document)
        .where(Document.kb_id == kb_id)
        .order_by(Document.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
    )

    return Page[DocumentRead](
        items=[DocumentRead.model_validate(item) for item in rows.all()],
        total=total,
        page=page,
        size=size,
    )


@router.get(
    "/{kb_id}/documents/{document_id}",
    response_model=DocumentRead,
    summary="文档详情与处理状态",
)
async def get_document(
    db: DbSession,
    current_user: CurrentUser,
    kb_id: int,
    document_id: int,
) -> Document:
    await get_owned_kb(kb_id, db, current_user)
    return await _get_document(db, kb_id, document_id)


@router.post(
    "/{kb_id}/documents/{document_id}/reprocess",
    response_model=DocumentRead,
    summary="重新解析文档",
)
async def reprocess_document(
    db: DbSession,
    background: BackgroundTasks,
    current_user: CurrentUser,
    kb_id: int,
    document_id: int,
) -> Document:
    """解析失败或改了切分参数后，用它重建索引。"""
    await get_owned_kb(kb_id, db, current_user)
    document = await _get_document(db, kb_id, document_id)

    # 只清向量，源文件留着重新解析
    await remove_document_vectors(kb_id, document.id)
    document.status = DocumentStatus.PENDING
    document.error_message = None
    document.chunk_count = 0
    document.page_count = 0
    await db.commit()
    await db.refresh(document)

    background.add_task(process_document, document.id)
    return document


@router.delete(
    "/{kb_id}/documents/{document_id}",
    response_model=Message,
    summary="删除文档",
)
async def delete_document(
    db: DbSession,
    current_user: CurrentUser,
    kb_id: int,
    document_id: int,
) -> Message:
    await get_owned_kb(kb_id, db, current_user)
    document = await _get_document(db, kb_id, document_id)

    await remove_document_vectors(kb_id, document.id)
    await remove_stored_file(document.stored_path)
    await db.delete(document)
    await db.commit()
    return Message(detail="文档已删除")
