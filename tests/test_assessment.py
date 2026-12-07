import unittest

from backend.modules.assessment.questions import get_question, load_questions, _candidate_order, LEVEL_ORDER
from frontend.assessment import DIFFICULTY_SEQUENCE, init_state, submit, advance, should_finish, result_level


class AssessmentTests(unittest.TestCase):
    def test_fallback_reaches_opposite_end(self):
        qs = load_questions()
        for start, remaining in [("L1", "L3"), ("L3", "L1")]:
            excluded = {q["id"] for q in qs if q["difficulty"] != remaining}
            self.assertEqual(get_question(start, excluded)["difficulty"], remaining)
        for level in LEVEL_ORDER:
            self.assertEqual(set(_candidate_order(level)), set(LEVEL_ORDER))

    def test_result_level_mapping(self):
        cases = {
            0: "L1", 1: "L1",
            2: "L1.5", 3: "L1.5",
            4: "L2",
            5: "L2.5", 6: "L2.5",
            7: "L3", 8: "L3",
        }
        for correct, expected in cases.items():
            self.assertEqual(result_level(correct), expected)

    def test_submit_counts_correct(self):
        s = {}; init_state(s)
        good = lambda *_: dict(correct=True, correct_letter="A", explanation="ok")
        bad = lambda *_: dict(correct=False, correct_letter="B", explanation="ok")
        s["assess_current_question"] = {"id": "q1", "difficulty": "L2"}
        submit(s, "A", good)
        s["assess_awaiting_next"] = False
        s["assess_current_question"] = {"id": "q2", "difficulty": "L2"}
        submit(s, "A", bad)
        self.assertEqual(s["assess_question_count"], 2)
        self.assertEqual(s["assess_correct_count"], 1)

    def test_duplicate_submission_is_ignored(self):
        s = {}; init_state(s)
        s["assess_current_question"] = {"id": "q", "difficulty": "L2"}
        grade = lambda *_: dict(correct=True, correct_letter="A", explanation="ok")
        submit(s, "A", grade); submit(s, "A", grade)
        self.assertEqual(s["assess_question_count"], 1)
        self.assertEqual(s["assess_correct_count"], 1)

    def test_advance_fetches_next_sequence_difficulty(self):
        s = {}; init_state(s)
        fetched = []

        def fetch(level):
            fetched.append(level)
            return {"id": f"q{len(fetched)}", "difficulty": level}

        s["assess_current_question"] = {"id": "q0", "difficulty": "L1"}
        submit(s, "A", lambda *_: dict(correct=True, correct_letter="A", explanation="ok"))
        advance(s, fetch)
        self.assertEqual(fetched, [DIFFICULTY_SEQUENCE[1]])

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

    def test_should_finish_after_eight(self):
        s = {}; init_state(s)
        s["assess_question_count"] = 7
        self.assertFalse(should_finish(s))
        s["assess_question_count"] = 8
        self.assertTrue(should_finish(s))
