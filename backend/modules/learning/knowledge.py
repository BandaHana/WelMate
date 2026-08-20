"""
知识库加载器 - 读取合并后的 all_knowledge_base.jsonl（710 条，四种类型）

四种记录类型：
- knowledge_card    知识卡片（289）—— 推荐 / 结构化讲解
- qa_pair           问答对（205）  —— WebChat 检索
- rag_chunk         RAG 切块（167）—— 预留检索增强
- b_layer_insight   通俗书话术（49）—— 比喻/误区补充

数据来源：/Users/mirrorjiang/Projects/WelMate/知识库输出/汇总/all_knowledge_base.jsonl
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List

_KB_PATH = Path(__file__).parent / "knowledge_base" / "all_knowledge_base.jsonl"


@lru_cache(maxsize=1)
def load_all() -> List[Dict[str, Any]]:
    """解析整份 JSONL，返回全部记录（一次加载后缓存）。

    健壮性：单条坏数据跳过并告警，绝不因个别行格式问题让整个知识库
    失效/接口 500（避免前端出现空响应 + undefined JSON 报错）。
    """
    records: List[Dict[str, Any]] = []
    try:
        with open(_KB_PATH, encoding="utf-8") as f:
            for line_no, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError as e:
                    print(f"[knowledge] 第 {line_no} 行 JSON 解析失败，已跳过: {e}")
    except FileNotFoundError:
        # 知识库缺失时优雅降级，避免整个模块崩溃
        print(f"[knowledge] 未找到知识库文件: {_KB_PATH}")
        return []
    return records


def _by_type(rec_type: str) -> List[Dict[str, Any]]:
    return [r for r in load_all() if r.get("type") == rec_type]


def get_cards() -> List[Dict[str, Any]]:
    """所有知识卡片"""
    return _by_type("knowledge_card")


def get_qa_pairs() -> List[Dict[str, Any]]:
    """所有问答对"""
    return _by_type("qa_pair")


def get_rag_chunks() -> List[Dict[str, Any]]:
    """所有 RAG 切块（预留）"""
    return _by_type("rag_chunk")


def get_theme_options() -> List[str]:
    """可选的学习主题（用于前端引导选项）"""
    themes = []
    for c in get_cards():
        t = c.get("module_theme")
        if t and t not in themes:
            themes.append(t)
    return themes


def render_card(card: Dict[str, Any]) -> Dict[str, Any]:
    """把知识卡片渲染成 .chat 接口的 TopicResponse 形状（title/summary/content）"""
    parts = [card.get("plain_definition", "")]

    if card.get("example"):
        parts.append(f"\n**📌 例子**：{card['example']}")
    if card.get("detail"):
        parts.append(f"\n**📖 详细讲解**：{card['detail']}")
    if card.get("common_misconception"):
        parts.append(f"\n**⚠️ 常见误区**：{card['common_misconception']}")
    if card.get("domestic_mapping"):
        parts.append(f"\n**🧭 国内对应**：{card['domestic_mapping']}")

    quiz = card.get("quiz")
    if isinstance(quiz, dict) and quiz.get("question") and quiz.get("answer"):
        parts.append(f"\n**🎯 测验**：{quiz['question']}\n> 答案：{quiz['answer']}")
        if quiz.get("explanation"):
            parts.append(f"> 📝 {quiz['explanation']}")

    if card.get("theory_source"):
        parts.append(f"\n**📚 理论出处**：{card['theory_source']}")

    return {
        "id": card.get("id", ""),
        "title": card.get("title", "(未命名)"),
        "summary": card.get("plain_definition", ""),
        "content": "\n\n".join(parts),
        "difficulty": card.get("difficulty", ""),
        "module_theme": card.get("module_theme", ""),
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
    }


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

    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in scored]