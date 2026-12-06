"""Adaptive assessment transitions, independent of Streamlit and HTTP.

定级采用「连对/连错才升降级」的阶梯模型，降低"蒙对"对定级的影响：
- 连续答对 STREAK_TO_MOVE 题，等级 +0.5（封顶 L3）；
- 连续答错 STREAK_TO_MOVE 题，等级 −0.5（保底 L1）；
- 单次答对/答错只累计连击，不改变等级；方向反转即清空对方连击。
"""
LEVEL_VALUE = {"L1": 1.0, "L1.5": 1.5, "L2": 2.0, "L2.5": 2.5, "L3": 3.0}
VALUE_LEVEL = {v: k for k, v in LEVEL_VALUE.items()}

# 升降级所需的连续答对/答错题数。
STREAK_TO_MOVE = 2


def init_state(s):
    """初始化定级测试的会话状态字段（幂等，已存在的字段不覆盖）。

    参数:
        s: Streamlit 的 session_state 对象，所有字段以 "assess_" 为前缀写入。
    """
    defaults = dict(
        started=False,
        finished=False,
        intro_seen=False,
        current_level=2.0,          # 当前估计等级（数值化，从 L2 起步）
        streak_correct=0,           # 连续答对次数，用于升 0.5 判定
        streak_wrong=0,             # 连续答错次数，用于降 0.5 判定
        streak_at_top=0,            # 在 L3 连续答对次数，用于提前结束
        streak_at_bottom=0,         # 在 L1 连续答错次数，用于提前结束
        question_count=0,
        correct_count=0,
        used_ids=[],
        current_question=None,
        current_feedback=None,
        awaiting_next=False,
        loading_error=None,
    )
    for key, value in defaults.items():
        s.setdefault(f"assess_{key}", value)


def _move_level(s, correct: bool) -> None:
    """按「连对/连错才升降级」更新当前等级。

    参数:
        s: Streamlit 的 session_state 对象。
        correct: 本道题是否答对（bool）。

    规则:
        连续答对达到 STREAK_TO_MOVE 时等级 +0.5（封顶 3.0）并清零连对；
        连续答错达到 STREAK_TO_MOVE 时等级 −0.5（保底 1.0）并清零连错；
        方向反转时清空对方连击。
    """
    if correct:
        s["assess_streak_correct"] += 1
        s["assess_streak_wrong"] = 0
        if s["assess_streak_correct"] >= STREAK_TO_MOVE:
            s["assess_current_level"] = min(3.0, s["assess_current_level"] + 0.5)
            s["assess_streak_correct"] = 0
    else:
        s["assess_streak_wrong"] += 1
        s["assess_streak_correct"] = 0
        if s["assess_streak_wrong"] >= STREAK_TO_MOVE:
            s["assess_current_level"] = max(1.0, s["assess_current_level"] - 0.5)
            s["assess_streak_wrong"] = 0


def should_finish(s):
    """判断是否结束测评。

    参数:
        s: Streamlit 的 session_state 对象。

    返回:
        bool：已答满 8 题，或已答满 5 题且在 L3 连续答对 / 在 L1 连续答错达到阈值。
    """
    n = s["assess_question_count"]
    return n >= 8 or (n >= 5 and (
        s["assess_streak_at_top"] >= 2 or s["assess_streak_at_bottom"] >= 2))


def submit(s, letter, grade):
    """提交一道题的答案并判分，更新等级、连击与计数。

    参数:
        s: Streamlit 的 session_state 对象。
        letter: 用户选择的选项字母（A/B/C/D）。
        grade: 判分回调，签名 grade(qid, letter) -> dict，需含 "correct" 布尔字段。

    说明:
        无当前题、重复提交同一题、或已处于「下一题」状态时直接返回，不重复计分。
    """
    q = s["assess_current_question"]
    if q is None or s["assess_awaiting_next"] or q["id"] in s["assess_used_ids"]:
        return
    result = grade(q["id"], letter)
    if result is None:
        return
    correct = result["correct"]
    actual = LEVEL_VALUE[q["difficulty"]]

    _move_level(s, correct)

    # 极端档位的连击用于提前结束（在 L3 连对 / 在 L1 连错）。
    s["assess_streak_at_top"] = s["assess_streak_at_top"] + 1 if actual == 3.0 and correct else 0
    s["assess_streak_at_bottom"] = s["assess_streak_at_bottom"] + 1 if actual == 1.0 and not correct else 0

    s["assess_correct_count"] += int(correct)
    s["assess_question_count"] += 1
    s["assess_used_ids"].append(q["id"])
    s["assess_current_feedback"] = {"given": letter, **result}
    s["assess_awaiting_next"] = True


def advance(s, fetch):
    """推进到下一题，或在满足结束条件时标记为已完成。

    参数:
        s: Streamlit 的 session_state 对象。
        fetch: 抽题回调，签名 fetch(level_label: str) -> dict。
    """
    if not s["assess_awaiting_next"]:
        return
    s["assess_current_question"] = None
    s["assess_current_feedback"] = None
    s["assess_awaiting_next"] = False
    if should_finish(s):
        s["assess_finished"] = True
        return
    s["assess_current_question"] = fetch(VALUE_LEVEL[s["assess_current_level"]])
