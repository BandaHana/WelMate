"""
知识库入库：把 all_knowledge_base.jsonl 全量灌进 SQLite（四张结构化表）。

- JSONL 为唯一数据源（单点维护）。
- 幂等：表已非空则跳过，不重复导入。
- 调用时机：应用启动时（backend/app.py 的 on_startup）。
"""

import json
from pathlib import Path

from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import BLayerInsight, KnowledgeCard, QAPair, RAGChunk

KB_PATH = (
    Path(__file__).resolve().parent
    / "modules" / "learning" / "knowledge_base" / "all_knowledge_base.jsonl"
)


def _insert(db: Session, rec: dict) -> None:
    rt = rec.get("type")
    if rt == "knowledge_card":
        db.add(KnowledgeCard(
            id=rec.get("id"),
            title=rec.get("title"),
            module_theme=rec.get("module_theme"),
            plain_definition=rec.get("plain_definition"),
            example=rec.get("example"),
            detail=rec.get("detail"),
            theory_source=rec.get("theory_source"),
            domestic_mapping=rec.get("domestic_mapping"),
            common_misconception=rec.get("common_misconception"),
            quiz=rec.get("quiz"),
            prev=rec.get("prev"),
            next=rec.get("next"),
            official_override=rec.get("official_override"),
            difficulty=rec.get("difficulty"),
            raw_json=rec,
        ))
    elif rt == "qa_pair":
        db.add(QAPair(
            id=rec.get("id"),
            question=rec.get("question"),
            question_variants=rec.get("question_variants") or [],
            answer=rec.get("answer"),
            follow_up=rec.get("follow_up"),
            source=rec.get("source"),
            is_advice=bool(rec.get("is_advice")),
            raw_json=rec,
        ))
    elif rt == "rag_chunk":
        db.add(RAGChunk(
            id=rec.get("id"),
            source=rec.get("source"),
            topic_tags=rec.get("topic_tags") or [],
            summary=rec.get("summary"),
            text=rec.get("text"),
            raw_json=rec,
        ))
    elif rt == "b_layer_insight":
        db.add(BLayerInsight(
            id=rec.get("id"),
            insight_type=rec.get("insight_type"),
            topic=rec.get("topic"),
            content=rec.get("content"),
            source=rec.get("source"),
            is_authoritative=bool(rec.get("is_authoritative")),
            usage_note=rec.get("usage_note"),
            analogy=rec.get("analogy"),
            quote=rec.get("quote"),
            supplement_to=rec.get("supplement_to"),
            raw_json=rec,
        ))


def ensure_seeded() -> int:
    """表为空时把 JSONL 全量导入数据库，返回本次导入条数（0 = 已存在/跳过）。"""
    with SessionLocal() as db:
        if db.query(KnowledgeCard).first() is not None:
            return 0  # 已入库，跳过

        try:
            with open(KB_PATH, encoding="utf-8") as f:
                records = [json.loads(line) for line in f if line.strip()]
        except FileNotFoundError:
            print(f"[seed] 知识库 JSONL 缺失: {KB_PATH}")
            return 0

        for rec in records:
            _insert(db, rec)
        db.commit()
        print(f"[seed] 知识库全量入库完成，共 {len(records)} 条")
        return len(records)