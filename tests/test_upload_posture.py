import unittest

import pandas as pd

from src.analytics.posture_estimator import PostureEstimator, upload_posture_status
from src.analytics.posture_timeline import build_posture_timeline


class TestUploadPosture(unittest.TestCase):
    def test_missing_wrist(self):
        for side, other in (("left", "right"), ("right", "left")):
            points = [dict(landmark_name=name, x=x, y=y, observable=True)
                      for name, x, y in (("left_shoulder", 10, 20),
                                         ("right_shoulder", 60, 20),
                                         (side + "_wrist", 30, 60))]
            result = PostureEstimator().estimate(points)
            self.assertEqual(result["hand_raise_status"], "unknown")
            self.assertEqual(upload_posture_status(
                result["hand_raise_status"], result["left_arm"], result["right_arm"]
            ), f"{side}_lowered_{other}_unknown")

    def test_preserve_known(self):
        for status in ("left_raised_right_unknown", "both_hands_lowered",
                       "neither_hand_raised", "both_hands_raised"):
            self.assertEqual(upload_posture_status(status, "unknown", "unknown"), status)

    def test_unknown_remains_unknown(self):
        self.assertEqual(upload_posture_status("unknown", "unknown", "unknown"), "unknown")

    def test_level(self):
        self.assertEqual(upload_posture_status("unknown", "shoulder_level", "unknown"),
                         "left_shoulder_level_right_unknown")
        self.assertEqual(upload_posture_status("unknown", "unknown", "shoulder_level"),
                         "right_shoulder_level_left_unknown")

    def test_timeline_splits_sides_and_preserves_frames(self):
        arms = [("lowered", "unknown"), ("lowered", "unknown"),
                ("unknown", "lowered"), ("unknown", "unknown")]
        frames = pd.DataFrame([
            dict(session_id="demo", frame_index=i, timestamp_seconds=i/24,
                 hand_raise_status=upload_posture_status("unknown", *pair))
            for i, pair in enumerate(arms)
        ])
        timeline = build_posture_timeline(frames, 24)
        self.assertEqual(timeline.frame_count.tolist(), [2, 1, 1])
        self.assertEqual(timeline.hand_raise_status.tolist(),
                         ["left_lowered_right_unknown", "right_lowered_left_unknown", "unknown"])
