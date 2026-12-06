"""定级测试：积分制，固定 8 题，答完统一定级。

- 8 道题难度从易到难（DIFFICULTY_SEQUENCE）。
- 答对 1 题 +1 分，答错 0 分，满分 8 分。
- 答完 8 题后按答对题数一次性定级（result_level）。
- 答题过程中不回显对错与解析。
"""
LEVEL_VALUE = {"L1": 1.0, "L1.5": 1.5, "L2": 2.0, "L2.5": 2.5, "L3": 3.0}
VALUE_LEVEL = {v: k for k, v in LEVEL_VALUE.items()}

# 8 道题的固定难度序列（从易到难）。
DIFFICULTY_SEQUENCE = ["L1", "L1.5", "L1.5", "L2", "L2", "L2.5", "L2.5", "L3"]
TOTAL_QUESTIONS = len(DIFFICULTY_SEQUENCE)


def result_level(correct_count: int) -> str:
    """按答对题数定级（8 题制）。

    参数:
        correct_count: 答对的题数。

    返回:
        等级标签（L1 / L1.5 / L2 / L2.5 / L3）。
    """
    if correct_count <= 1:
        return "L1"
    if correct_count <= 3:
        return "L1.5"
    if correct_count == 4:
        return "L2"
    if correct_count <= 6:
        return "L2.5"
    return "L3"


def init_state(s):
    """初始化定级测试的会话状态字段（幂等，已存在的字段不覆盖）。

    参数:
        s: Streamlit 的 session_state 对象，所有字段以 "assess_" 为前缀写入。
    """
    defaults = dict(
        started=False,
        finished=False,
        intro_seen=False,
        question_count=0,       # 已答题数
        correct_count=0,        # 答对题数
        used_ids=[],            # 已用题目 id（避免重复抽题）
        current_question=None,
        awaiting_next=False,
        loading_error=None,
    )
    for key, value in defaults.items():
        s.setdefault(f"assess_{key}", value)


def should_finish(s):
    """判断是否答满固定题数。

    参数:
        s: Streamlit 的 session_state 对象。

    返回:
        bool：已答满 TOTAL_QUESTIONS 题。
    """
    return s["assess_question_count"] >= TOTAL_QUESTIONS


def submit(s, letter, grade):
    """提交一道题的答案并判分，累计答对题数（不回显对错）。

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
    s["assess_correct_count"] += int(result["correct"])
    s["assess_question_count"] += 1
    s["assess_used_ids"].append(q["id"])
    s["assess_awaiting_next"] = True


def advance(s, fetch):
    """推进到下一题（按固定难度序列），或在答满时标记为已完成。

    参数:
        s: Streamlit 的 session_state 对象。
        fetch: 抽题回调，签名 fetch(level_label: str) -> dict。
    """
    if not s["assess_awaiting_next"]:
        return
    s["assess_current_question"] = None
    s["assess_awaiting_next"] = False
    if should_finish(s):
        s["assess_finished"] = True
        return
    s["assess_current_question"] = fetch(DIFFICULTY_SEQUENCE[s["assess_question_count"]])
