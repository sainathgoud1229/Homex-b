import unittest

from src.analytics.temporal_smoothing import TemporalSmoother


def samples(n):
    return [dict(frame_index=i, timestamp_seconds=i/24, track_id=2,
                 session_id="demo", landmark_name="left_wrist", segment_id="S1",
                 body_reference_available=True, normalized_x=float(i), normalized_y=0)
            for i in range(n)]


class TestTemporalGaps(unittest.TestCase):
    def setUp(self):
        self.smoother = TemporalSmoother(24)

    def test_centered_median_and_edges(self):
        rows = samples(5)
        rows[2]["normalized_y"] = 100
        out, _, _ = self.smoother.smooth(rows)
        self.assertEqual([r["smoothed_normalized_y"] for r in out], [None,None,0,None,None])
        self.assertEqual(rows[2]["normalized_y"], 100)

    def test_hidden_reference(self):
        rows = samples(13)
        rows[6]["body_reference_available"] = False
        out, runs, _ = self.smoother.smooth(rows)
        self.assertEqual([r["smoothed_samples"] for r in runs], [2, 2])
        self.assertIsNone(out[6]["smoothing_run_id"])
        self.assertFalse(out[9]["smoothed_movement_available"])
        self.assertAlmostEqual(out[10]["smoothed_normalized_speed_per_second"], 24)

    def test_frame_skip(self):
        rows = samples(11)
        del rows[5]
        _, runs, _ = self.smoother.smooth(rows)
        self.assertEqual([r["smoothed_samples"] for r in runs], [1, 1])

    def test_clock_gap(self):
        rows = samples(10)
        for row in rows[5:]:
            row["timestamp_seconds"] += 1
        _, runs, _ = self.smoother.smooth(rows)
        self.assertEqual(len(runs), 2)

    def test_mixed_sessions(self):
        rows = samples(5)
        rows[-1]["session_id"] = "other"
        with self.assertRaisesRegex(ValueError, "Mixed sessions"):
            self.smoother.smooth(rows)

    def test_recorded_run_lengths(self):
        for n, expected in ((8, 4), (42, 38)):
            _, runs, _ = self.smoother.smooth(samples(n))
            self.assertEqual(runs[0]["smoothed_samples"], expected)
            self.assertFalse(runs[0]["frequency_span_eligible"])

    def test_three_second_boundary(self):
        for n, expected in ((76, False), (77, True)):
            _, runs, _ = self.smoother.smooth(samples(n))
            self.assertEqual(runs[0]["frequency_span_eligible"], expected)
