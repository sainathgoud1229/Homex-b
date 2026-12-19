import math
import unittest
from unittest.mock import patch

from src.analytics.session_movement import MovementSession


def session(period=5, frames=241, omit=(), split=False, side=1, fps=20, clock=None):
    m = MovementSession("slow", fps)
    for i in range(frames):
        t = i / 20
        y = 30 * math.cos(2 * math.pi * (t-1) / period) if period else 0
        points = [("left_shoulder", 20, 60), ("right_shoulder", 80, 60),
                  ("left_elbow", 10, 60-y), ("right_elbow", 90, 60-side*y)]
        person = dict(track_id=2 if split and i > 119 else 1, track_confirmed=True,
                      pose_available=True, quality={"quality_status": "valid"},
                      landmarks=[dict(landmark_name=n, x=x, y=v, observable=True)
                                 for n, x, v in points])
        m.add(clock(i) if clock else t, [] if i in omit else [person])
    return m


def reviews(**kwargs):
    return [e for t in session(**kwargs).report()["tracks"] for e in t["slow_elbow_reviews"]]


class TestSlowElbow(unittest.TestCase):
    def test_two_cycles(self):
        e, = reviews()
        self.assertEqual(e["cycle_count"], 2)
        self.assertAlmostEqual(e["frequency_hz"], .2, places=2)
        self.assertEqual(e["missing_frames"], 0)
        self.assertTrue(e["review_required"])
        self.assertEqual(e, reviews()[0])

    def test_short_gap_preserves_metrics(self):
        m = session(omit=[50, 51])
        track, = m.report()["tracks"]
        self.assertEqual(track.pop("slow_elbow_reviews")[0]["missing_frames"], 2)
        with patch("src.analytics.session_movement.slow_elbow_reviews", return_value=[]):
            baseline, = m.report()["tracks"]
        baseline.pop("slow_elbow_reviews")
        self.assertEqual(track, baseline)

    def test_long_gap_splits(self):
        self.assertFalse(reviews(omit=range(50, 54)))

    def test_excess_missing(self):
        self.assertFalse(reviews(omit=range(40, 99, 3)))

    def test_track_switch(self):
        self.assertFalse(reviews(split=True))

    def test_stationary(self):
        self.assertFalse(reviews(period=0))

    def test_one_cycle(self):
        self.assertFalse(reviews(frames=160))

    def test_opposed_or_single_arm(self):
        for side in (-1, 0):
            self.assertFalse(reviews(side=side))

    def test_fast(self):
        self.assertFalse(reviews(period=1))

    def test_live_irregular_clock(self):
        e, = reviews(fps=None, clock=lambda i: i/20 + .008*math.sin(i))
        self.assertEqual(e["cycle_count"], 2)
        self.assertAlmostEqual(e["frequency_hz"], .2, delta=.01)
        self.assertEqual(e["missing_frames"], 0)

    def test_live_stall(self):
        self.assertFalse(reviews(fps=None, clock=lambda i: i/20 + (i >= 80)))

    def test_live_missing_pair_splits(self):
        self.assertFalse(reviews(fps=None, omit=[80]))

    def test_live_low_rate(self):
        self.assertFalse(reviews(fps=None, clock=lambda i: i/3))

    def test_live_stationary(self):
        self.assertFalse(reviews(period=0, fps=None))

    def test_live_track_switch(self):
        self.assertFalse(reviews(fps=None, split=True))

    def test_unverified_clock(self):
        self.assertEqual(session().report(False)["tracks"], [])
