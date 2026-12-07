"""知识库增删改查。所有接口都限定在当前用户自己的数据范围内。"""

import asyncio

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import delete, func, select

from app.api.deps import CurrentUser, DbSession
from app.models.document import Document
from app.models.knowledge_base import KnowledgeBase
from app.schemas.common import Message, Page
from app.schemas.knowledge_base import (
    KnowledgeBaseCreate,
    KnowledgeBaseRead,
    KnowledgeBaseUpdate,
)
from app.services import vector_store

router = APIRouter(prefix="/knowledge-bases", tags=["知识库"])


async def _get_owned_kb(db: DbSession, kb_id: int, owner_id: int) -> KnowledgeBase:
    """按 id 取知识库，同时校验归属；不存在与不属于当前用户返回同一个 404。"""
    kb = await db.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == kb_id, KnowledgeBase.owner_id == owner_id
        )
    )
    if kb is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="知识库不存在"
        )
    return kb


@router.post(
    "",
    response_model=KnowledgeBaseRead,
    status_code=status.HTTP_201_CREATED,
    summary="创建知识库",
)
async def create_knowledge_base(
    payload: KnowledgeBaseCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> KnowledgeBaseRead:
    kb = KnowledgeBase(
        name=payload.name,
        description=payload.description,
        owner_id=current_user.id,
    )
    db.add(kb)
    await db.commit()
    await db.refresh(kb)
    return KnowledgeBaseRead.model_validate(kb)


@router.get("", response_model=Page[KnowledgeBaseRead], summary="我的知识库列表")
async def list_knowledge_bases(
    db: DbSession,
    current_user: CurrentUser,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
) -> Page[KnowledgeBaseRead]:
    total = await db.scalar(
        select(func.count())
        .select_from(KnowledgeBase)
        .where(KnowledgeBase.owner_id == current_user.id)
    ) or 0

    # 一次左连接把文档数一起查出来，避免 N+1
    rows = await db.execute(
        select(
            KnowledgeBase,
            func.count(Document.id).label("document_count"),
        )
        .outerjoin(Document, Document.kb_id == KnowledgeBase.id)
        .where(KnowledgeBase.owner_id == current_user.id)
        .group_by(KnowledgeBase.id)
        .order_by(KnowledgeBase.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
    )

    items: list[KnowledgeBaseRead] = []
    for kb, document_count in rows.all():
        item = KnowledgeBaseRead.model_validate(kb)
        item.document_count = document_count
        items.append(item)

    return Page[KnowledgeBaseRead](items=items, total=total, page=page, size=size)


@router.get("/{kb_id}", response_model=KnowledgeBaseRead, summary="知识库详情")
async def get_knowledge_base(
    kb_id: int,
    db: DbSession,
    current_user: CurrentUser,
) -> KnowledgeBaseRead:
    kb = await _get_owned_kb(db, kb_id, current_user.id)
    document_count = await db.scalar(
        select(func.count()).select_from(Document).where(Document.kb_id == kb.id)
    ) or 0
    item = KnowledgeBaseRead.model_validate(kb)
    item.document_count = document_count
    return item


@router.patch("/{kb_id}", response_model=KnowledgeBaseRead, summary="更新知识库")
async def update_knowledge_base(
    kb_id: int,
    payload: KnowledgeBaseUpdate,
    db: DbSession,
    current_user: CurrentUser,
) -> KnowledgeBaseRead:
    kb = await _get_owned_kb(db, kb_id, current_user.id)

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(kb, field, value)

    await db.commit()
    await db.refresh(kb)
    return KnowledgeBaseRead.model_validate(kb)


@router.delete("/{kb_id}", response_model=Message, summary="删除知识库")
async def delete_knowledge_base(
    kb_id: int,
    db: DbSession,
    current_user: CurrentUser,
) -> Message:
    kb = await _get_owned_kb(db, kb_id, current_user.id)
    # 显式删除子表记录，不依赖数据库外键级联（SQLite 默认不开外键约束）
    await db.execute(delete(Document).where(Document.kb_id == kb.id))
    await db.delete(kb)
    await db.commit()
    # 向量库整个 collection 一起删掉，否则索引会一直残留占空间
    await asyncio.to_thread(vector_store.drop_collection, kb.id)
    return Message(detail="知识库已删除")
