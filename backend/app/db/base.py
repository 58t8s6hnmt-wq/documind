"""ORM 基类。所有模型继承 Base 后才会被 metadata 收集、参与建表。"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
