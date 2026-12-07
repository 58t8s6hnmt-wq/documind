"""模型聚合导入。

建表和关系解析都依赖这里把全部模型加载进 metadata，
新增模型后记得在下面补一行。
"""

from app.models.document import Document, DocumentStatus
from app.models.knowledge_base import KnowledgeBase
from app.models.user import User

__all__ = ["User", "KnowledgeBase", "Document", "DocumentStatus"]
