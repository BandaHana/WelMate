"""
知识库加载器 - 从 SQLite 数据库读取（四张结构化表，全量已入库）。

数据流：all_knowledge_base.jsonl --(seed:启动时)--> SQLite 四张表 --> 本模块查询。

四种记录类型：
- knowledge_card    知识卡片（289）—— 推荐 / 结构化讲解
- qa_pair           问答对（205）  —— WebChat 检索
- rag_chunk         RAG 切块（167）—— 预留检索增强
- b_layer_insight   通俗书话术（49）—— 比喻/误区补充
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, Dict, List

from sqlalchemy.orm import Session, aliased

from ...database import SessionLocal
from ...models import BLayerInsight, KnowledgeCard, QAPair, RAGChunk
from ...services.lexical import alias_terms, tokens


# ── ORM 行 → 原始记录 dict（结构与 JSONL 源一致，供 render/search 使用）──

def _card_to_record(row: KnowledgeCard, prev_title: str | None, next_title: str | None) -> Dict[str, Any]:
    return {
        "type": "knowledge_card",
        "id": row.id,
        "title": row.title,
        "module_theme": row.module_theme,
        "plain_definition": row.plain_definition,
        "example": row.example,
        "detail": row.detail,
        "theory_source": row.theory_source,
        "domestic_mapping": row.domestic_mapping,
        "common_misconception": row.common_misconception,
        "quiz": row.quiz,
        "prev": row.prev,
        "prev_title": prev_title,
        "next": row.next,
        "next_title": next_title,
        "official_override": row.official_override,
        "difficulty": row.difficulty,
    }


def _qa_to_record(row: QAPair) -> Dict[str, Any]:
    return {
        "type": "qa_pair",
        "id": row.id,
        "question": row.question,
        "question_variants": row.question_variants or [],
        "answer": row.answer,
        "follow_up": row.follow_up or [],
        "source": row.source,
        "is_advice": row.is_advice,
    }


def _rag_to_record(row: RAGChunk) -> Dict[str, Any]:
    return {
        "type": "rag_chunk",
        "id": row.id,
        "source": row.source,
        "topic_tags": row.topic_tags or [],
        "summary": row.summary,
        "text": row.text,
    }


def _bl_to_record(row: BLayerInsight) -> Dict[str, Any]:
    return {
        "type": "b_layer_insight",
        "id": row.id,
        "insight_type": row.insight_type,
        "topic": row.topic,
        "content": row.content,
        "source": row.source,
        "is_authoritative": row.is_authoritative,
        "usage_note": row.usage_note,
        "analogy": row.analogy,
        "quote": row.quote,
        "supplement_to": row.supplement_to,
    }


# ── 查询 ──

def _cards_with_neighbor_titles(db: Session):
    previous_card = aliased(KnowledgeCard)
    next_card = aliased(KnowledgeCard)
    return (
        db.query(KnowledgeCard, previous_card.title, next_card.title)
        .outerjoin(previous_card, KnowledgeCard.prev == previous_card.id)
        .outerjoin(next_card, KnowledgeCard.next == next_card.id)
    )


@lru_cache(maxsize=1)
def get_cards() -> List[Dict[str, Any]]:
    """所有知识卡片（进程内缓存；数据启动时已入库且只读）"""
    with SessionLocal() as db:
        return [
            _card_to_record(card, prev_title, next_title)
            for card, prev_title, next_title in _cards_with_neighbor_titles(db).all()
        ]


def get_card(card_id: str, db: Session) -> Dict[str, Any] | None:
    """按稳定 ID 查询单张知识卡片。"""
    row = _cards_with_neighbor_titles(db).filter(KnowledgeCard.id == card_id).one_or_none()
    return _card_to_record(*row) if row is not None else None


@lru_cache(maxsize=1)
def get_qa_pairs() -> List[Dict[str, Any]]:
    """所有问答对（进程内缓存）"""
    with SessionLocal() as db:
        return [_qa_to_record(r) for r in db.query(QAPair).all()]


@lru_cache(maxsize=1)
def get_rag_chunks() -> List[Dict[str, Any]]:
    """所有 RAG 切块（进程内缓存）"""
    with SessionLocal() as db:
        return [_rag_to_record(r) for r in db.query(RAGChunk).all()]


@lru_cache(maxsize=1)
def get_b_layer() -> List[Dict[str, Any]]:
    """所有通俗书话术（进程内缓存）"""
    with SessionLocal() as db:
        return [_bl_to_record(r) for r in db.query(BLayerInsight).all()]


@lru_cache(maxsize=1)
def get_theme_options() -> List[str]:
    """可选的学习主题（进程内缓存）"""
    with SessionLocal() as db:
        rows = db.query(KnowledgeCard.module_theme).distinct().all()
    return [t for (t,) in rows if t]


def get_counts() -> Dict[str, int]:
    """各类型条数（便于校验「全量」是否入库）"""
    with SessionLocal() as db:
        return {
            "knowledge_card": db.query(KnowledgeCard).count(),
            "qa_pair": db.query(QAPair).count(),
            "rag_chunk": db.query(RAGChunk).count(),
            "b_layer_insight": db.query(BLayerInsight).count(),
        }


# ── 渲染（DB 记录 dict → .chat 返回形状）──

def _plain_summary(text: str) -> str:
    cleaned = re.sub(r"(?m)^\s*(?:[-*>]+|\d+\.)\s*", "", text or "")
    cleaned = re.sub(r"[*_`#~]+", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def render_card(card: Dict[str, Any]) -> Dict[str, Any]:
    """把知识卡片渲染成支持 Markdown 排版的 TopicResponse 形状（title/summary/content）"""
    plain_definition = (card.get("plain_definition") or "").strip()
    parts: List[str] = []
    if plain_definition:
        parts.append(f"### 核心定义\n\n{plain_definition}")

    if card.get("example"):
        parts.append(f"### 通俗示例\n\n{card['example'].strip()}")
    if card.get("detail"):
        parts.append(f"### 深度解析\n\n{card['detail'].strip()}")
    if card.get("common_misconception"):
        parts.append(f"### 常见误区\n\n{card['common_misconception'].strip()}")
    if card.get("official_override"):
        parts.append(f"> **现行口径提示**：{card['official_override'].strip()}")

    quiz_question = ""
    quiz_answer = ""
    quiz_explanation = ""

    quiz = card.get("quiz")
    if isinstance(quiz, dict) and quiz.get("question"):
        quiz_question = quiz["question"].strip()
        quiz_answer = (quiz.get("answer") or "").strip()
        quiz_explanation = (quiz.get("explanation") or "").strip()
        parts.append(f"### 随堂测验\n\n{quiz_question}")

    theory_source = card.get("theory_source", "")

    return {
        "id": card.get("id", ""),
        "title": card.get("title", "(未命名)"),
        "summary": _plain_summary(plain_definition),
        "content": "\n\n".join(parts),
        "difficulty": card.get("difficulty", ""),
        "module_theme": card.get("module_theme", ""),
        "quiz_question": quiz_question,
        "quiz_answer": quiz_answer,
        "quiz_explanation": quiz_explanation,
        "theory_source": theory_source,
        "prev_id": card.get("prev") or "",
        "prev_title": card.get("prev_title") or "",
        "next_id": card.get("next") or "",
        "next_title": card.get("next_title") or "",
    }


def render_qa(qa: Dict[str, Any]) -> Dict[str, Any]:
    """把问答对渲染成支持 Markdown 排版的 TopicResponse 形状"""
    answer = (qa.get("answer") or "").strip()
    return {
        "id": qa.get("id", ""),
        "title": qa.get("question", "(未命名)"),
        "summary": _plain_summary(answer)[:80],
        "content": answer,
        "difficulty": "",
        "module_theme": "",
        "quiz_question": "",
        "quiz_answer": "",
        "quiz_explanation": "",
        "theory_source": "",
    }


# ── 检索 ──

def search(keyword: str) -> List[Dict[str, Any]]:
    """关键词检索：知识卡片(title/定义/讲解) + 问答对(问题/换说法)。

    返回排名后的「渲染结果」列表，供 .chat 接口取第一条。
    """
    kw = keyword.strip().lower()
    if not kw:
        return []

    cards = get_cards()
    qa_pairs = get_qa_pairs()
    scored = []

    # 卡片：按 title > plain_definition > detail 匹配度打分
    for c in cards:
        score = 0
        haystack = {
            "t": (c.get("title") or "").lower(),
            "d": (c.get("plain_definition") or "").lower(),
            "x": (c.get("detail") or "").lower(),
        }
        if kw in haystack["t"]:
            score = 30
        elif kw in haystack["d"]:
            score = 20
        elif kw in haystack["x"]:
            score = 10
        if score:
            scored.append((score, render_card(c)))

    # 问答对：问题 / 换说法 命中
    for q in qa_pairs:
        question_text = " ".join(
            [q.get("question", "")] + list(q.get("question_variants", []))
        ).lower()
        if kw in question_text:
            scored.append((25, render_qa(q)))

    query = tokens(kw)
    aliases = alias_terms(kw)
    existing = {result['id'] for _, result in scored}
    for records, render, title_key, body_key, alias_fields in (
        (cards, render_card, 'title', 'plain_definition', ('plain_definition', 'detail', 'domestic_mapping')),
        (qa_pairs, render_qa, 'question', 'answer', ('answer',)),
    ):
        for item in records:
            if item['id'] in existing:
                continue
            title = tokens(item.get(title_key, ''))
            body = tokens(item.get(body_key, ''))
            score = len(query & title) * 4 + len(query & body)
            if aliases:
                # 完整术语命中也算作证据，包括卡片详解及国内实践对照。
                alias_text = '\n'.join(item.get(field) or '' for field in alias_fields).lower()
                if any(term in alias_text for term in aliases):
                    score += 10
            if score >= 4:
                scored.append((score, render(item)))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in scored]
