import math
import unittest

from src.analytics.target_trajectory import extract_target_trajectory
from src.analytics.movement_features import MovementFeatureExtractor
from src.analytics.temporal_smoothing import TemporalSmoother
from src.events.repetition_detector import RepetitionDetector


def person(tid=2, x=50):
    return dict(track_id=tid, track_confirmed=True, pose_available=True,
                quality={"quality_status": "partial"},
                landmarks=[dict(landmark_name=name, observable=True, x=v, y=10)
                           for name, v in [("left_wrist", x), ("left_shoulder", 20),
                                           ("right_shoulder", 60), ("nose", 30)]])


def extract(groups):
    frames = ((i, i / 24, people) for i, people in enumerate(groups))
    return extract_target_trajectory(frames, session_id="demo", track_id=2, fps=24)


class TestTargetTrajectory(unittest.TestCase):
    def test_no_switch_or_face(self):
        rows, _, timeline, _ = extract([[person(1), person()], [person(1)]])
        self.assertEqual({r["track_id"] for r in rows}, {2})
        self.assertEqual(len(rows), 3)
        self.assertEqual(timeline[1]["target_status"], "target_tracking_unavailable")

    def test_hidden_wrist_only(self):
        p = person()
        p["landmarks"][0]["observable"] = False
        _, segments, _, _ = extract([[person()], [p], [person()]])
        self.assertEqual(sorted(s["sample_count"] for s in segments), [1, 1, 3, 3])

    def test_missing_frame_breaks_all(self):
        _, segments, _, _ = extract([[person()], [], [person()]])
        self.assertEqual(len(segments), 6)

    def test_quality_and_confirmation(self):
        a, b = person(), person()
        a["track_confirmed"] = False
        b["quality"]["quality_status"] = "review_required"
        self.assertFalse(extract([[a], [b]])[0])

    def test_bad_session_and_duplicate_target(self):
        with self.assertRaises(ValueError):
            extract([[dict(person(), session_id="other")]])
        with self.assertRaises(ValueError):
            extract([[person(), person()]])

    def test_bad_clock(self):
        with self.assertRaises(ValueError):
            extract_target_trajectory([(0, 0, []), (1, 0, [])],
                                      session_id="demo", track_id=2, fps=24)

    def test_periodic_target_end_to_end(self):
        rows, _, _, _ = extract([[person(1), person(2, 50 + 20 * math.sin(math.pi*i/8))]
                                 for i in range(193)])
        features, _ = MovementFeatureExtractor(24).extract(rows)
        signals, _, _ = TemporalSmoother(24).smooth(features)
        events, _ = RepetitionDetector(24).detect(signals, "demo", is_synthetic_test=True)
        self.assertTrue(events)
        for e in events:
            self.assertEqual((e["track_id"], e["landmark"]), (2, "left_wrist"))
            self.assertAlmostEqual(e["frequency_hz"], 1.5, delta=0.05)
