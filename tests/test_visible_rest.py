"""Two visible movement sequences should not absorb the intervening rest."""
import math
import unittest

from src.analytics.session_movement import MovementSession


def run_example(seconds, moving, live=False, jitter=0):
    session = MovementSession("rest-test", None if live else 24)
    for i in range(seconds * 24):
        t = i / 24
        dy = (30 if moving(t) else jitter) * math.sin(i * math.pi / 8)
        coords = [("left_shoulder", 10, 30), ("right_shoulder", 70, 30),
                  ("left_wrist", 20, 60 + dy)]
        session.add(t, [dict(
            track_id=2, track_confirmed=True, pose_available=True,
            quality={"quality_status": "partial"},
            landmarks=[dict(landmark_name=n, x=x, y=y, observable=True)
                       for n, x, y in coords])])
    return session.report()["tracks"][0]


class TestVisibleRest(unittest.TestCase):
    def test_two_bouts(self):
        for gap in (1, 2, 4):
            for live in (False, True):
                with self.subTest(gap=gap, live=live):
                    result = run_example(8 + gap, lambda t: t < 4 or t >= 4 + gap,
                                         live=live, jitter=0.2)
                    self.assertEqual(result["candidate_count"], 2)
                    first, second = result["events"]
                    self.assertLessEqual(first["end_seconds"], 4)
                    self.assertGreaterEqual(second["start_seconds"], 4 + gap)
                    self.assertNotEqual(first["event_id"], second["event_id"])
                    self.assertGreater(result["analysable_seconds"], 7.5 + gap)
                    self.assertAlmostEqual(result["events_per_minute"],
                                           120 / result["analysable_seconds"])

    def test_still_visible(self):
        result = run_example(10, lambda t: False, jitter=0.2)
        self.assertEqual(result["events"], [])
        self.assertEqual(result["events_per_minute"], 0)

    def test_uninterrupted(self):
        result = run_example(10, lambda t: True)
        self.assertEqual(result["candidate_count"], 1)
        self.assertAlmostEqual(result["events"][0]["frequency_hz"], 1.5)
