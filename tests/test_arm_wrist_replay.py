import math
import unittest
from scripts.replay_arm_wrist import analyse, compact, overlap


def sample(i,tid=2):
    points = [dict(landmark_name=n,observable=True,x=x,y=10)
              for n,x in (("left_shoulder",20),("right_shoulder",60),("nose",40),
                          ("left_wrist",50+20*math.sin(math.pi*i/8) if tid==2 else 50))]
    return dict(track_id=tid,track_confirmed=True,pose_available=True,
                quality={"quality_status":"valid"},landmarks=points)


class TestArmWristReplay(unittest.TestCase):
    def run_replay(self, history):
        return analyse(history,[i/24 for i in range(len(history))],24,"test",True)

    def test_separate_tracks_and_sides(self):
        result=self.run_replay([compact([sample(i),sample(i,3)]) for i in range(193)])
        self.assertEqual([(r["track_id"],r["wrist"]) for r in result if r["events"]],[(2,"left_wrist")])
        self.assertAlmostEqual(result[0]["events"][0]["frequency_hz"],1.5,delta=.05)
        self.assertEqual(result[1]["summary"]["analysis_status"],"insufficient_continuous_observation")
        self.assertEqual(result[2]["summary"]["analysis_status"],"analysis_completed")

    def test_no_cross_gap_candidate(self):
        result=self.run_replay([compact([sample(i)]) if i!=70 else [] for i in range(141)])
        self.assertEqual(result[0]["summary"]["analysis_status"],"insufficient_continuous_observation")

    def test_compact_excludes_face_and_unassigned(self):
        data=compact([sample(0),dict(track_id=None)])
        self.assertEqual(len(data),1)
        self.assertNotIn("nose",str(data))

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            analyse([[]],[],24,"test",True)

    def test_overlap(self):
        self.assertEqual(overlap(1,2,2,3),0)
        self.assertAlmostEqual(overlap(1,3,2,4),1/3)
