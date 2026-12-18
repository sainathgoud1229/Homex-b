import math
import unittest

from scripts.replay_lower_body import JOINTS, analyse, verify_target


def person(i, tid=2, active="left_ankle", hidden=None):
    wave = math.sin(math.pi*i/8)
    points = []
    for name in (*JOINTS, "left_shoulder", "right_shoulder"):
        x = 80 if name.startswith("left") else 120
        y = 20 if "shoulder" in name else 80 if "knee" in name else 120
        points.append(dict(landmark_name=name, observable=name != hidden,
                           x=x+15*wave, y=y+(20*wave if name == active else 0)))
    return dict(track_id=tid, track_confirmed=True, pose_available=True,
                quality_status="valid", landmarks=points)


def run_frames(frames):
    return analyse(frames, [i/24 for i in range(len(frames))], 24, "demo", synthetic=True)


class TestLowerReplay(unittest.TestCase):
    def test_separate_tracks_and_joints(self):
        rows = run_frames([[person(i), person(i, 3, "right_knee")] for i in range(193)])
        hits = [(r["track_id"], r["landmark"]) for r in rows if r["events"]]
        self.assertEqual(hits, [(2, "left_ankle"), (3, "right_knee")])
        for row in rows:
            for event in row["events"]:
                self.assertAlmostEqual(event["frequency_hz"], 1.5, delta=.05)

    def test_short_target(self):
        rows = run_frames([[person(i)] for i in range(58)])
        verify_target(rows)
        with self.assertRaises(ValueError):
            verify_target(rows[:-1])

    def test_ankle_gap(self):
        rows = run_frames([[person(i, hidden="left_ankle" if 60 <= i < 133 else None)]
                           for i in range(193)])
        by_name = {r["landmark"]: r for r in rows}
        self.assertEqual(by_name["right_ankle"]["visible"], 193)
        self.assertEqual(by_name["left_ankle"]["visible"], 120)
        self.assertFalse(by_name["left_ankle"]["summary"]["eligible_signal_runs"])

    def test_no_shoulder_reference(self):
        rows = run_frames([[person(i, hidden="left_shoulder")] for i in range(193)])
        self.assertTrue(all(r["visible"] == 193 and r["normalized"] == 0
                            and not r["events"] for r in rows))

    def test_translation_alone(self):
        rows = run_frames([[person(i, active=None)] for i in range(193)])
        self.assertTrue(all(r["summary"]["eligible_signal_runs"] and not r["events"]
                            for r in rows))
