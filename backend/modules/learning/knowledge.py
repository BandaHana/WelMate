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

from typing import Any, Dict, List

from ...database import SessionLocal
from ...models import BLayerInsight, KnowledgeCard, QAPair, RAGChunk


# ── ORM 行 → 原始记录 dict（结构与 JSONL 源一致，供 render/search 使用）──

def _card_to_record(row: KnowledgeCard) -> Dict[str, Any]:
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
        "next": row.next,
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

def get_cards() -> List[Dict[str, Any]]:
    """所有知识卡片"""
    with SessionLocal() as db:
        return [_card_to_record(r) for r in db.query(KnowledgeCard).all()]


def get_qa_pairs() -> List[Dict[str, Any]]:
    """所有问答对"""
    with SessionLocal() as db:
        return [_qa_to_record(r) for r in db.query(QAPair).all()]


def get_rag_chunks() -> List[Dict[str, Any]]:
    """所有 RAG 切块"""
    with SessionLocal() as db:
        return [_rag_to_record(r) for r in db.query(RAGChunk).all()]


def get_b_layer() -> List[Dict[str, Any]]:
    """所有通俗书话术"""
    with SessionLocal() as db:
        return [_bl_to_record(r) for r in db.query(BLayerInsight).all()]


def get_theme_options() -> List[str]:
    """可选的学习主题（用于前端引导选项）"""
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

def render_card(card: Dict[str, Any]) -> Dict[str, Any]:
    """把知识卡片渲染成 .chat 接口的 TopicResponse 形状（title/summary/content）"""
    parts = [card.get("plain_definition", "")]

    if card.get("example"):
        parts.append(f"\n**示例**：{card['example']}")
    if card.get("detail"):
        parts.append(f"\n**深度解析**：{card['detail']}")
    if card.get("common_misconception"):
        parts.append(f"\n**常见误区**：{card['common_misconception']}")
    if card.get("domestic_mapping"):
        parts.append(f"\n**国内实践对照**：{card['domestic_mapping']}")

    quiz_question = ""
    quiz_answer = ""
    quiz_explanation = ""

    quiz = card.get("quiz")
    if isinstance(quiz, dict) and quiz.get("question"):
        quiz_question = quiz["question"]
        quiz_answer = quiz.get("answer", "")
        quiz_explanation = quiz.get("explanation", "")
        parts.append(f"\n**测验**：{quiz_question}")

    theory_source = card.get("theory_source", "")

    return {
        "id": card.get("id", ""),
        "title": card.get("title", "(未命名)"),
        "summary": card.get("plain_definition", ""),
        "content": "\n\n".join(parts),
        "difficulty": card.get("difficulty", ""),
        "module_theme": card.get("module_theme", ""),
        "quiz_question": quiz_question,
        "quiz_answer": quiz_answer,
        "quiz_explanation": quiz_explanation,
        "theory_source": theory_source,
    }


def render_qa(qa: Dict[str, Any]) -> Dict[str, Any]:
    """把问答对渲染成 .chat 接口的 TopicResponse 形状"""
    return {
        "id": qa.get("id", ""),
        "title": qa.get("question", "(未命名)"),
        "summary": qa.get("answer", "")[:80],
        "content": qa.get("answer", ""),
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

    scored = []

    # 卡片：按 title > plain_definition > detail 匹配度打分
    for c in get_cards():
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
    for q in get_qa_pairs():
        q_steam = " ".join(
            [q.get("question", "")] + list(q.get("question_variants", []))
        ).lower()
        if kw in q_steam:
            scored.append((25, render_qa(q)))

    from ...services.lexical import tokens
    query=tokens(kw)
    existing={r['id'] for _,r in scored}
    for item,render,title_key,body_key in [(c,render_card,'title','plain_definition') for c in get_cards()] + [(q,render_qa,'question','answer') for q in get_qa_pairs()]:
        if item['id'] in existing:continue
        title=tokens(item.get(title_key,''));body=tokens(item.get(body_key,''))
        score=len(query & title)*4+len(query & body)
        if score>=4:
            scored.append((score,render(item)))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in scored]
