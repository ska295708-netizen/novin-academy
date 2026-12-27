import tempfile
import unittest
from pathlib import Path

from core.state import AttemptRecord, CourseState, PendingTask, compute_next_interval


class TestCourseState(unittest.TestCase):
    def test_spaced_repetition_intervals(self) -> None:
        self.assertEqual(compute_next_interval(None, 2, None, False), 1)
        self.assertEqual(compute_next_interval(None, 3, None, False), 2)
        self.assertEqual(compute_next_interval(3, 3, 2, False), 4)
        self.assertEqual(compute_next_interval(3, 4, 4, False), 8)
        self.assertEqual(compute_next_interval(4, 4, 8, False), 8)
        self.assertEqual(compute_next_interval(3, 3, 4, True), 1)

    def test_assessment_protection_and_switch(self) -> None:
        course = CourseState(course_id="python-basics", title="Python Basics", goal="Sort photos")
        course.pause(
            PendingTask(
                mode="assessment",
                attempt_id="a1",
                skill_id="loops",
                prompt="Write a loop over filenames.",
                criterion="Handles list without mutating it",
            )
        )
        self.assertTrue(course.is_assessment_protected())
        with self.assertRaises(PermissionError):
            course.record_hint(1)

        course.switch_pending_to_practice()
        self.assertFalse(course.is_assessment_protected())
        self.assertTrue(course.check_due)
        course.record_hint(2)
        self.assertEqual(course.pending.highest_hint, 2)

    def test_close_session_save_load_and_export(self) -> None:
        course = CourseState(course_id="fa-en-tutor", title="دوره پایتون", goal="اتوماسیون فایل‌ها")
        rec = course.close_session(
            goal="یادگیری متغیرها",
            assessment="practice",
            attempts=[
                AttemptRecord(
                    attempt_id="att-1",
                    skill_id="variables",
                    mode="practice",
                    prompt="Which part is the variable name in `count = 3`?",
                    criterion="Identifies `count`",
                    response="count",
                    highest_hint=1,
                    level=2,
                    verdict="pass",
                )
            ],
            today_iso="2026-12-26",
        )
        self.assertEqual(rec.session_number, 1)
        self.assertEqual(course.closed_sessions, 1)
        self.assertEqual(course.skills["variables"].due_session, 2)

        with self.assertRaises(ValueError):
            course.close_session(
                goal="Invalid solo",
                assessment="solo",
                attempts=[
                    AttemptRecord(
                        attempt_id="att-2",
                        skill_id="variables",
                        mode="assessment",
                        prompt="p",
                        criterion="c",
                        highest_hint=2,
                        level=3,
                    )
                ],
            )

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "course.json"
            course.save(p)
            loaded = CourseState.load(p)
            self.assertEqual(loaded.course_id, course.course_id)
            self.assertEqual(loaded.closed_sessions, 1)
            md = loaded.export_markdown()
            self.assertIn("`variables`", md)
            self.assertIn("L2", md)

    def test_delete_skill_and_clear_pending(self) -> None:
        course = CourseState(course_id="cleanup-test", title="تست حذف", goal="بررسی حذف")
        course.close_session(
            goal="بخش اول",
            assessment="practice",
            attempts=[
                AttemptRecord(
                    attempt_id="a1",
                    skill_id="intro",
                    mode="practice",
                    prompt="p",
                    criterion="c",
                    level=2,
                )
            ],
        )
        course.pause(
            PendingTask(
                mode="practice",
                attempt_id="a2",
                skill_id="intro",
                prompt="p2",
                criterion="c2",
            )
        )
        self.assertTrue(course.delete_skill("intro"))
        self.assertNotIn("intro", course.skills)
        self.assertIsNone(course.pending)
        self.assertFalse(course.delete_skill("nonexistent"))


if __name__ == "__main__":
    unittest.main()
