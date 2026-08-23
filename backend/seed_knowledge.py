"""
知识库入库：把 all_knowledge_base.jsonl 全量灌进 SQLite（四张结构化表）。

- JSONL 为唯一数据源（单点维护）。
- 启动时读取 backend/modules/learning/knowledge_base/all_knowledge_base.jsonl。
- 幂等：文件 hash 未变化则跳过；变化则清空四张表后重新导入。
- 调用时机：应用启动时（backend/app.py 的 on_startup）。
"""

import hashlib
import json
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import BLayerInsight, KnowledgeCard, QAPair, RAGChunk

KB_DIR = (
    Path(__file__).resolve().parent
    / "modules" / "learning" / "knowledge_base"
)
KB_PATH = KB_DIR / "all_knowledge_base.jsonl"

def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _ensure_seed_meta(db: Session) -> None:
    db.execute(text("CREATE TABLE IF NOT EXISTS kb_seed_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT)"))
    db.commit()


def _get_seed_meta(db: Session, key: str) -> str | None:
    row = db.execute(text("SELECT meta_value FROM kb_seed_meta WHERE meta_key = :k"), {"k": key}).first()
    return row[0] if row else None


def _set_seed_meta(db: Session, key: str, value: str) -> None:
    db.execute(
        text("INSERT OR REPLACE INTO kb_seed_meta (meta_key, meta_value) VALUES (:k, :v)"),
        {"k": key, "v": value},
    )
    db.commit()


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
    """全量同步 JSONL 到 SQLite。

    - 读取 backend/modules/learning/knowledge_base/all_knowledge_base.jsonl。
    - 文件 hash 与上次入库一致时跳过；否则清空四张表后重新导入。
    """
    kb_path = KB_PATH

    if not kb_path.exists():
        print(f"[seed] 知识库 JSONL 缺失: {kb_path}")
        return 0

    try:
        with open(kb_path, encoding="utf-8") as f:
            records = [json.loads(line) for line in f if line.strip()]
    except Exception as exc:
        print(f"[seed] 知识库 JSONL 解析失败: {kb_path} ({exc})")
        return 0

    if not records:
        print(f"[seed] 知识库 JSONL 为空，保留现有数据: {kb_path}")
        return 0

    file_hash = _file_sha256(kb_path)

    with SessionLocal() as db:
        _ensure_seed_meta(db)
        if _get_seed_meta(db, "kb_sha256") == file_hash and db.query(KnowledgeCard).first() is not None:
            return 0  # 数据未变化，跳过

        # 清空旧数据后全量导入
        for table in ("knowledge_card", "qa_pair", "rag_chunk", "b_layer_insight"):
            db.execute(text(f"DELETE FROM {table}"))
        for rec in records:
            _insert(db, rec)
        _set_seed_meta(db, "kb_sha256", file_hash)
        db.commit()
        print(f"[seed] 知识库全量入库完成，共 {len(records)} 条")
        return len(records)