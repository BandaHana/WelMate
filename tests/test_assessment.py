import unittest
from unittest.mock import patch

from backend.modules.assessment.questions import get_question, load_questions, _candidate_order, LEVEL_ORDER
from frontend.assessment import init_state, submit, advance, should_finish


class AssessmentTests(unittest.TestCase):
    def test_fallback_reaches_opposite_end(self):
        qs = load_questions()
        for start, remaining in [("L1", "L3"), ("L3", "L1")]:
            excluded = {q["id"] for q in qs if q["difficulty"] != remaining}
            self.assertEqual(get_question(start, excluded)["difficulty"], remaining)
        for level in LEVEL_ORDER:
            self.assertEqual(set(_candidate_order(level)), set(LEVEL_ORDER))

    def test_actual_difficulty_and_duplicate_submission(self):
        s = {}; init_state(s)
        s["assess_current_level"] = 3.0
        s["assess_streak_at_top"] = 1
        s["assess_current_question"] = {"id": "q", "difficulty": "L2"}
        grade = lambda *_: dict(correct=True, correct_letter="A", explanation="ok")
        submit(s, "A", grade); submit(s, "A", grade)
        self.assertEqual(s["assess_current_level"], 2.5)
        self.assertEqual(s["assess_streak_at_top"], 0)
        self.assertEqual(s["assess_question_count"], 1)

    def test_failed_next_question_does_not_restore_old_question(self):
        s = {}; init_state(s)
        s["assess_current_question"] = {"id": "old", "difficulty": "L2"}
        submit(s, "A", lambda *_: dict(correct=False, correct_letter="B", explanation="ok"))
        advance(s, lambda *_: None)
        self.assertIsNone(s["assess_current_question"])
        self.assertEqual(s["assess_question_count"], 1)
        advance(s, lambda *_: self.fail("advance must be idempotent"))

    def test_failed_grading_keeps_progress(self):
        s = {}; init_state(s)
        s["assess_current_question"] = {"id": "q", "difficulty": "L2"}
        submit(s, "A", lambda *_: None)
        self.assertEqual(s["assess_question_count"], 0)
        self.assertEqual(s["assess_used_ids"], [])

    def test_minimum_and_cap(self):
        s = {}; init_state(s)
        s["assess_streak_at_top"] = 2
        s["assess_question_count"] = 4
        self.assertFalse(should_finish(s))
        s["assess_question_count"] = 5
        self.assertTrue(should_finish(s))
        s["assess_streak_at_top"] = 0
        s["assess_question_count"] = 8
        self.assertTrue(should_finish(s))
