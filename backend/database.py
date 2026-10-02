"""数据库引擎 / 建表"""

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker

from .config import DATABASE_URL

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


def init_db():
    """启动时调用，自动创建所有表（含知识库四张结构化表）"""
    from . import models  # 导入以把模型注册进 Base.metadata
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI 依赖：获取一个 session，请求结束时关闭"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
