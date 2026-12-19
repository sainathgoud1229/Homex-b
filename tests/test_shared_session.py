import unittest

from src.analytics.shared_session import shared_code, link_report


class SharedSessionTests(unittest.TestCase):
    def test_codes(self):
        for code in ("PS2-001", "case_A", "9", "Z"*64):
            self.assertEqual(shared_code(code), code)

    def test_invalid(self):
        for value in (" ", "x/y", "../x", "-start", "x"*65, 7, "x\n"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                shared_code(value)

    def test_blank_uses_run(self):
        for code in (None, ""):
            report = link_report(dict(session_id="run", tracks=[]), code)
            self.assertEqual(report["shared_session_id"], "run")

    def test_link_both_kinds_without_changing_run(self):
        for run in ("upload", "live"):
            events = [dict(event_id="one", session_id=run), dict(event_id="two", session_id=run)]
            track = dict(events=events[:1], slow_elbow_reviews=events[1:])
            report = link_report(dict(session_id=run, tracks=[track]), "PS2-001")
            self.assertEqual(report["session_id"], run)
            for event in events:
                self.assertEqual(event["shared_session_id"], "PS2-001")
                self.assertEqual(event["session_id"], run)

    def test_invalid_does_not_mutate(self):
        report = dict(session_id="run", tracks=[])
        with self.assertRaises(ValueError):
            link_report(report, "a b")
        self.assertNotIn("shared_session_id", report)
