"""
SQLAlchemy 模型：知识库四张结构化表（全量入库）

四种记录类型各建一张表，已建模字段完整；另存 raw_json 保留原始完整记录，
保证「全量」无损——即使某条记录含尚未建模的字段，也不丢任何数据。
"""

from sqlalchemy import JSON, Boolean, Column, String, Text

from .database import Base


class KnowledgeCard(Base):
    """知识卡片（type=knowledge_card）"""
    __tablename__ = "knowledge_card"

    id = Column(String, primary_key=True)            # 如 GRLC-ch1-01
    rec_type = Column(String, default="knowledge_card")
    title = Column(String)
    module_theme = Column(String)                    # 主流金融产品 / 宏观经济常识 / ...
    plain_definition = Column(Text)
    example = Column(Text)
    detail = Column(Text)
    theory_source = Column(Text)
    domestic_mapping = Column(Text)
    common_misconception = Column(Text)
    quiz = Column(JSON)                              # {"question","answer","explanation"}
    prev = Column(String)                            # 卡片链
    next = Column(String)
    official_override = Column(Text)
    difficulty = Column(String)                      # L1零基础 / L2入门 / L3进阶
    raw_json = Column(JSON)                          # 原始完整记录（保底）


class QAPair(Base):
    """问答对（type=qa_pair）"""
    __tablename__ = "qa_pair"

    id = Column(String, primary_key=True)            # 如 QA-001
    rec_type = Column(String, default="qa_pair")
    question = Column(Text)
    question_variants = Column(JSON)                 # 换说法列表
    answer = Column(Text)
    follow_up = Column(JSON)                         # 追问列表
    source = Column(Text)
    is_advice = Column(Boolean, default=False)
    raw_json = Column(JSON)


class RAGChunk(Base):
    """RAG 切块（type=rag_chunk）"""
    __tablename__ = "rag_chunk"

    id = Column(String, primary_key=True)            # 如 RAG-001
    rec_type = Column(String, default="rag_chunk")
    source = Column(Text)
    topic_tags = Column(JSON)                        # 主题标签列表
    summary = Column(Text)
    text = Column(Text)
    raw_json = Column(JSON)


class BLayerInsight(Base):
    """通俗书话术/比喻/误区（type=b_layer_insight）"""
    __tablename__ = "b_layer_insight"

    id = Column(String, primary_key=True)            # 如 BL-001
    rec_type = Column(String, default="b_layer_insight")
    insight_type = Column(String)                    # analogy / misconception / ...
    topic = Column(String)
    content = Column(Text)
    source = Column(Text)
    is_authoritative = Column(Boolean, default=False)
    usage_note = Column(Text)
    analogy = Column(JSON)
    quote = Column(Text)
    supplement_to = Column(JSON)
    raw_json = Column(JSON)

from sqlalchemy import DateTime, Integer, Float
from datetime import datetime, timezone


def utc_now():
    return datetime.now(timezone.utc)


class LearningProgress(Base):
    __tablename__ = 'learning_progress'
    learner_id = Column(String, primary_key=True)
    card_id = Column(String, primary_key=True)
    learned_at = Column(DateTime(timezone=True), default=utc_now)


class SimulationAttempt(Base):
    __tablename__ = 'simulation_attempt'
    id = Column(String, primary_key=True)
    learner_id = Column(String, index=True, nullable=False)
    case_id = Column(Integer, nullable=False)
    choice = Column(String, nullable=False)
    correct = Column(Boolean, nullable=False)
    score = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class SimulatedPosition(Base):
    __tablename__ = 'simulated_position'
    learner_id = Column(String, primary_key=True)
    symbol = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    shares = Column(Integer, nullable=False)
    entry_price = Column(Float, nullable=False)
    source = Column(String, nullable=False)
    as_of = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class SimulationCase(Base):
    __tablename__ = 'simulation_case'
    id = Column(Integer, primary_key=True)
    content = Column(JSON, nullable=False)


class SimulationFeedback(Base):
    """Immutable feedback snapshot; old attempts are kept intact."""
    __tablename__ = 'simulation_feedback'
    attempt_id = Column(String, primary_key=True)
    content = Column(JSON, nullable=False)


class MarketCache(Base):
    __tablename__ = 'market_cache'
    key = Column(String, primary_key=True)
    content = Column(JSON, nullable=False)
    fetched_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class WatchItem(Base):
    __tablename__ = 'watch_item'
    learner_id = Column(String, primary_key=True)
    symbol = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class StockView(Base):
    __tablename__ = 'stock_view'
    id = Column(String, primary_key=True)
    learner_id = Column(String, index=True, nullable=False)
    symbol = Column(String, nullable=False)
    source = Column(String, nullable=False)
    as_of = Column(String)
    viewed_at = Column(DateTime(timezone=True), default=utc_now)


class VideoProgress(Base):
    __tablename__ = 'video_progress'
    learner_id = Column(String, primary_key=True)
    bvid = Column(String, primary_key=True)
    completed = Column(Boolean, default=False, nullable=False)
    favorite = Column(Boolean, default=False, nullable=False)
    later = Column(Boolean, default=False, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
