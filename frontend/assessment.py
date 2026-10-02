"""Adaptive assessment transitions, independent of Streamlit and HTTP."""
LEVEL_VALUE = {"L1": 1.0, "L1.5": 1.5, "L2": 2.0, "L2.5": 2.5, "L3": 3.0}
VALUE_LEVEL = {v: k for k, v in LEVEL_VALUE.items()}


def init_state(s):
    defaults = dict(started=False, finished=False, intro_seen=False, current_level=2.0,
                    streak_at_top=0, streak_at_bottom=0, question_count=0,
                    correct_count=0, used_ids=[], current_question=None,
                    current_feedback=None, awaiting_next=False, loading_error=None)
    for key, value in defaults.items():
        s.setdefault(f"assess_{key}", value)


def should_finish(s):
    n = s["assess_question_count"]
    return n >= 8 or (n >= 5 and (
        s["assess_streak_at_top"] >= 2 or s["assess_streak_at_bottom"] >= 2))


def submit(s, letter, grade):
    q = s["assess_current_question"]
    if q is None or s["assess_awaiting_next"] or q["id"] in s["assess_used_ids"]:
        return
    result = grade(q["id"], letter)
    if result is None:
        return
    correct = result["correct"]
    actual = LEVEL_VALUE[q["difficulty"]]
    s["assess_current_level"] = min(3.0, actual + .5) if correct else max(1.0, actual - .5)
    s["assess_streak_at_top"] = s["assess_streak_at_top"] + 1 if actual == 3.0 and correct else 0
    s["assess_streak_at_bottom"] = s["assess_streak_at_bottom"] + 1 if actual == 1.0 and not correct else 0
    s["assess_correct_count"] += int(correct)
    s["assess_question_count"] += 1
    s["assess_used_ids"].append(q["id"])
    s["assess_current_feedback"] = {"given": letter, **result}
    s["assess_awaiting_next"] = True


def advance(s, fetch):
    if not s["assess_awaiting_next"]:
        return
    s["assess_current_question"] = None
    s["assess_current_feedback"] = None
    s["assess_awaiting_next"] = False
    if should_finish(s):
        s["assess_finished"] = True
        return
    s["assess_current_question"] = fetch(VALUE_LEVEL[s["assess_current_level"]])
