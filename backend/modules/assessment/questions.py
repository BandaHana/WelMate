"""定级测试题库：从知识库 JSONL 中解析出规范的选择题。

只保留 ``knowledge_card`` 记录里 ``quiz`` 字段为 dict 的条目，
且题干必须包含至少 3 个 A/B/C/D 选项标记、答案以字母开头且字母在
选项范围内。其余简答题（答案是一段解释）不进入定级题库。

解析结果在进程内用 ``lru_cache`` 缓存；重启即重载，与已有的
``seed_knowledge`` 流程互不依赖。
"""

from __future__ import annotations

import json
import random
import re
from functools import lru_cache
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
KNOWLEDGE_JSONL = (
    CURRENT_DIR.parent / "learning" / "knowledge_base" / "all_knowledge_base.jsonl"
)

# 选项标记：（A）/ (A) / A. / A．/ A) / A）/ A、
OPTION_RE = re.compile(r"(?:[（(]([A-D])[）)]|(?<![A-Za-z])([A-D])[\.．)）、])")
# 答案以（A）/(A) 或字母开头（后接标点/空白/字符串末尾）
ANSWER_LETTER_RE = re.compile(r"^\s*[（(]?([A-D])(?=[）)\.．)、\s]|$)")

# 难度数值化，用于回退
LEVEL_ORDER = ["L1", "L1.5", "L2", "L2.5", "L3"]
LEVEL_INDEX = {lv: i for i, lv in enumerate(LEVEL_ORDER)}


@lru_cache(maxsize=1)
def load_questions() -> list[dict]:
    """读取并解析全部可用选择题。"""
    if not KNOWLEDGE_JSONL.exists():
        return []

    questions: list[dict] = []
    with open(KNOWLEDGE_JSONL, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if record.get("type") != "knowledge_card":
                continue
            quiz = record.get("quiz")
            if not isinstance(quiz, dict):
                continue

            question_text = (quiz.get("question") or "").strip()
            answer_text = (quiz.get("answer") or "").strip()
            explanation = (quiz.get("explanation") or "").strip()
            if not question_text or not answer_text:
                continue

            parsed = _parse_question(
                card_id=record.get("id", ""),
                difficulty=record.get("difficulty", ""),
                question_text=question_text,
                answer_text=answer_text,
                explanation=explanation,
            )
            if parsed is not None:
                questions.append(parsed)

    from .supplemental import questions as extra_questions
    questions.extend(extra_questions())
    return questions


def _parse_question(
    *,
    card_id: str,
    difficulty: str,
    question_text: str,
    answer_text: str,
    explanation: str,
) -> dict | None:
    """把一条卡片 quiz 解析成结构化选择题；不满足条件则返回 None。"""
    # 找出题干中所有选项标记（按出现顺序，去重）
    seen: list[str] = []
    for m in OPTION_RE.finditer(question_text):
        letter = m.group(1) or m.group(2)
        if letter not in seen:
            seen.append(letter)
    if len(seen) < 3:
        return None

    m = ANSWER_LETTER_RE.match(answer_text)
    if not m:
        return None
    correct_letter = m.group(1)
    if correct_letter not in seen:
        return None

    # 切分 stem + options：第一个标记之前是题干，标记之间是选项正文。
    # 记录每个（去重后的）选项标记的 (字母, 标记起点, 标记后正文起点)。
    first_match = None
    markers: list[tuple[str, int, int]] = []
    for mm in OPTION_RE.finditer(question_text):
        letter = mm.group(1) or mm.group(2)
        if any(l == letter for l, _, _ in markers):
            continue
        markers.append((letter, mm.start(), mm.end()))
        if first_match is None:
            first_match = mm
    assert first_match is not None  # len(seen)>=3 保证
    stem = question_text[: first_match.start()].strip().rstrip("：:，,。. ")

    options: list[dict] = []
    for i, (letter, _mark_start, text_start) in enumerate(markers):
        next_start = (
            markers[i + 1][1] if i + 1 < len(markers) else len(question_text)
        )
        text = question_text[text_start:next_start].strip().strip("：:，,。. 　")
        options.append({"letter": letter, "text": text})

    if len(options) < 3 or any(not o["text"] for o in options):
        return None

    return {
        "id": card_id,
        "source_card_id": card_id,
        "difficulty": difficulty,
        "stem": stem,
        "options": options,
        "correct_letter": correct_letter,
        "explanation": explanation or answer_text,
    }


@lru_cache(maxsize=1)
def _by_difficulty() -> dict[str, list[dict]]:
    buckets: dict[str, list[dict]] = {lv: [] for lv in LEVEL_ORDER}
    for q in load_questions():
        d = q.get("difficulty")
        if d in buckets:
            buckets[d].append(q)
    return buckets


def _candidate_order(difficulty: str) -> list[str]:
    """给定目标难度，返回按"就近回退"排序的难度桶列表。"""
    if difficulty not in LEVEL_INDEX:
        return list(LEVEL_ORDER)
    idx = LEVEL_INDEX[difficulty]
    order = [LEVEL_ORDER[idx]]
    for delta in (d for n in range(1, len(LEVEL_ORDER)) for d in (n, -n)):
        j = idx + delta
        if 0 <= j < len(LEVEL_ORDER):
            order.append(LEVEL_ORDER[j])
    return order


def get_question(
    difficulty: str = "L2",
    exclude_ids: set[str] | None = None,
) -> dict | None:
    """从指定难度桶随机抽一道不在 exclude_ids 中的题。

    若该桶抽完，按 ±0.5 / ±1.0 / ±1.5 档就近回退；全部抽完则返回 None。
    """
    exclude = exclude_ids or set()
    buckets = _by_difficulty()
    for level in _candidate_order(difficulty):
        pool = [q for q in buckets.get(level, []) if q["id"] not in exclude]
        if pool:
            return random.choice(pool)
    return None


def get_question_by_id(qid: str) -> dict | None:
    for q in load_questions():
        if q["id"] == qid:
            return q
    return None
