"""数据库会话与引擎。

生产环境使用 PostgreSQL 16（DATABASE_URL 从环境变量读取，不写在代码里）。
引擎采用懒加载，避免导入模块时就强制连接数据库导致测试环境无法导入。
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/member_space",
)

class Base(DeclarativeBase):
    pass

_engine = None
_factory = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(DATABASE_URL, pool_pre_ping=True, future=True)
    return _engine


def get_session_factory():
    global _factory
    if _factory is None:
        _factory = sessionmaker(bind=get_engine(), autoflush=False,
                                autocommit=False, future=True)
    return _factory


def get_db():
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()
