import unittest

from src.analytics.movement_features import MovementFeatureExtractor


def frame(i=0, x=0, y=0, width=20):
    return [dict(session_id="A", track_id=2, timestamp_seconds=i/24, frame_index=i,
                 landmark_name=name, segment_id=name, x=x+dx*width, y=y+dy*width)
            for name, dx, dy in (("left_shoulder", 0, 0), ("right_shoulder", 1, 0),
                                 ("left_wrist", 1.5, 0.5))]


def wrists(rows):
    features, _ = MovementFeatureExtractor(24).extract(rows)
    return [r for r in features if r["landmark_name"] == "left_wrist"]


class TestBodyNormalization(unittest.TestCase):
    def test_translation_and_uniform_scale(self):
        a, b = wrists(frame() + frame(1, 75, 42, 60))
        self.assertEqual((a["normalized_x"], a["normalized_y"]), (1, 0.5))
        self.assertEqual(b["normalized_displacement"], 0)
        self.assertGreater(b["displacement_pixels"], 0)

    def test_session_boundary(self):
        rows = frame()
        rows[-1]["session_id"] = "B"
        with self.assertRaises(ValueError):
            wrists(rows)

    def test_unlabelled_batches(self):
        rows = frame()
        del rows[0]["session_id"]
        with self.assertRaises(ValueError):
            wrists(rows)
        for r in rows:
            r.pop("session_id", None)
        self.assertTrue(wrists(rows)[0]["body_reference_available"])

    def test_no_borrowing_from_other_track(self):
        rows = frame()
        rows[-1]["track_id"] = 3
        self.assertIsNone(wrists(rows)[0]["normalized_x"])

    def test_missing_reference_breaks_velocity(self):
        rows = frame() + frame(1)[1:] + frame(2) + frame(3)
        for row in rows:
            if row["landmark_name"] == "left_shoulder" and row["frame_index"] >= 2:
                row["segment_id"] = "left_shoulder_2"
        a, b, c, d = wrists(rows)
        self.assertIsNone(b["normalized_y"])
        self.assertFalse(c["normalized_movement_available"])
        self.assertTrue(d["normalized_movement_available"])

    def test_minimum_width(self):
        self.assertIsNone(wrists(frame(width=9))[0]["normalized_x"])
        self.assertEqual(wrists(frame(width=10))[0]["normalized_x"], 1)

    def test_timestamp_mismatch(self):
        rows = frame()
        rows[-1]["timestamp_seconds"] += 0.01
        self.assertFalse(wrists(rows)[0]["body_reference_available"])
