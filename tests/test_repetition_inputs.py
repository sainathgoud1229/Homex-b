import math
import unittest

from src.events.repetition_detector import RepetitionDetector


def signal(n=193, track=2):
    return [
        dict(session_id="demo", track_id=track, track_confirmed=True,
             landmark_name="left_wrist", smoothing_available=True,
             smoothing_run_id="A", frame_index=i, timestamp_seconds=i / 24,
             smoothed_normalized_x=0,
             smoothed_normalized_y=0.5 * math.sin(math.pi * i / 8))
        for i in range(n)
    ]


class TestRepetitionInputs(unittest.TestCase):
    def detect(self, rows):
        return RepetitionDetector(24).detect(rows, "demo", is_synthetic_test=True)

    def test_mixed_sessions(self):
        rows = signal()
        rows[40]["session_id"] = "other"
        with self.assertRaisesRegex(ValueError, "session mismatch"):
            self.detect(rows)

    def test_short_target(self):
        self.assert_unavailable(signal(69))

    def assert_unavailable(self, rows):
        events, summary = self.detect(rows)
        self.assertEqual(events, [])
        self.assertEqual(summary["continuous_windows"], 0)
        self.assertEqual(summary["analysis_status"], "insufficient_continuous_observation")

    def test_missing_frame(self):
        rows = signal()
        del rows[80]
        self.assert_unavailable(rows)

    def test_bad_clock(self):
        rows = signal()
        rows[65]["timestamp_seconds"] += 0.03
        self.assert_unavailable(rows)

    def test_visible_stationary(self):
        rows = signal()
        for row in rows:
            row["smoothed_normalized_y"] = 0
        events, summary = self.detect(rows)
        self.assertFalse(events)
        self.assertEqual(summary["analysis_status"], "analysis_completed")
        self.assertEqual(summary["continuous_windows"], 1)

    def test_independent_tracks(self):
        events, summary = self.detect(signal() + signal(track=3))
        self.assertEqual([e["track_id"] for e in events], [2, 3])
        self.assertEqual(summary["continuous_windows"], 2)
        for event in events:
            self.assertAlmostEqual(event["frequency_hz"], 1.5)
