import math
import unittest

from scripts.replay_arm_wrist import ELBOWS, analyse, analyse_landmarks, compact


def person(i, tid=1, moving="left_elbow", shift=0):
    points = []
    for name, x in (("left_shoulder", 10), ("right_shoulder", 50),
                    ("left_elbow", 5), ("right_elbow", 55), ("left_wrist", 4)):
        y = 40 + (20*math.sin(math.pi*i/8) if name == moving else 0)
        points.append(dict(landmark_name=name, x=x+shift, y=y, observable=True))
    return dict(track_id=tid, pose_available=True, track_confirmed=True,
                quality={"quality_status": "partial"}, landmarks=points)


def replay(history):
    return analyse_landmarks(history, [i/24 for i in range(len(history))],
                             24, "demo", ELBOWS, synthetic=True)


class TestElbowReplay(unittest.TestCase):
    def test_sides_and_tracks(self):
        rows = replay([compact([person(i), person(i, 2, "right_elbow")], include_elbows=True)
                       for i in range(193)])
        hits = [(r["track_id"],r["landmark"]) for r in rows if r["events"]]
        self.assertEqual(hits, [(1,"left_elbow"), (2,"right_elbow")])
        self.assertAlmostEqual(rows[0]["events"][0]["frequency_hz"], 1.5, delta=.05)

    def test_hidden_elbow(self):
        history = []
        for i in range(141):
            p = person(i)
            if i == 70:
                p["landmarks"][2]["observable"] = False
            history.append(compact([p], include_elbows=True))
        left, right = replay(history)
        self.assertEqual(left["summary"]["analysis_status"], "insufficient_continuous_observation")
        self.assertFalse(left["events"])
        self.assertEqual(right["visible"], 141)

    def test_translation_only(self):
        rows = replay([compact([person(i, moving=None, shift=15*math.sin(i/3))],
                               include_elbows=True) for i in range(193)])
        self.assertTrue(all(not r["events"] for r in rows))
        self.assertTrue(all(r["summary"]["analysis_status"]=="analysis_completed" for r in rows))

    def test_wrist_unchanged(self):
        frames = [[person(i, moving="left_wrist")] for i in range(193)]
        times = [i/24 for i in range(193)]
        def run(flag):
            return analyse([compact(f,include_elbows=flag) for f in frames],times,24,"demo",True)
        self.assertEqual(run(False),run(True))
        self.assertTrue(run(True)[0]["events"])

    def test_no_wrist_substitution(self):
        rows = replay([compact([person(i,moving="left_wrist")]) for i in range(193)])
        self.assertTrue(all(not r["events"] and r["visible"]==0 for r in rows))
