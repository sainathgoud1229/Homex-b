import math
import unittest

from scripts.replay_arm_wrist import TORSO, analyse_landmarks, compact


def pose(i, tid=1, motion=True, hidden=None, width=40):
    wave = math.sin(math.pi*i/8)
    shift = 20*wave if motion else 0
    points = [("left_shoulder", 0, 0), ("right_shoulder", width, 0),
              ("left_hip", shift, 60), ("right_hip", shift+width, 60)]
    # Apply common translation and zoom as nuisance motion.
    scale = 1 + .2*wave
    return dict(track_id=tid, track_confirmed=True, pose_available=True,
                quality={"quality_status": "valid"},
                landmarks=[dict(landmark_name=name, observable=name != hidden,
                                x=100+25*wave+x*scale, y=100+y*scale)
                           for name, x, y in points])


def replay(generate):
    history = [compact(generate(i), include_torso=True) for i in range(193)]
    return analyse_landmarks(history, [i/24 for i in range(193)], 24, "demo",
                             (TORSO,), synthetic=True)


class TestTorsoReplay(unittest.TestCase):
    def test_independent_tracks_and_zoom(self):
        active, quiet = replay(lambda i: [pose(i), pose(i, 2, motion=False)])
        event = active["events"][0]
        self.assertAlmostEqual(event["frequency_hz"], 1.5, delta=.05)
        self.assertEqual(event["review_status"], "not_applicable_synthetic")
        self.assertEqual(quiet["summary"]["analysis_status"], "analysis_completed")
        self.assertFalse(quiet["events"])

    def test_gap_splits_each_landmark(self):
        for name in ("left_hip", "right_hip", "left_shoulder", "right_shoulder"):
            with self.subTest(name=name):
                row, = replay(lambda i: [pose(i, hidden=name if 65 <= i <= 127 else None)])
                self.assertEqual(row["visible"], 130)
                self.assertEqual(row["summary"]["analysis_status"],
                                 "insufficient_continuous_observation")
                self.assertFalse(row["events"])

    def test_never_borrow_hips(self):
        rows = replay(lambda i: [pose(i, hidden="left_hip"), pose(i, 2, hidden="right_hip")])
        self.assertEqual([r["visible"] for r in rows], [0, 0])

    def test_narrow_shoulders(self):
        row, = replay(lambda i: [pose(i, width=4)])
        self.assertEqual(row["normalized"], 0)
        self.assertFalse(row["events"])

    def test_opt_in(self):
        self.assertEqual(len(compact([pose(0)])[0]["landmarks"]), 2)
        self.assertEqual(len(compact([pose(0)], include_torso=True)[0]["landmarks"]), 4)
