import unittest

from src.analytics.session_movement import MovementSession


def person(tid=None, pose=True, quality="valid", confirmed=True, points=False):
    marks = [dict(landmark_name=name, observable=True, x=x, y=50)
             for name, x in (("left_shoulder", 10), ("right_shoulder", 60), ("left_elbow", 20))]
    return dict(track_id=tid, pose_available=pose, track_confirmed=confirmed,
                quality=dict(quality_status=quality), landmarks=marks if points else [])


class TestObservationAudit(unittest.TestCase):
    def test_reasons(self):
        s = MovementSession("demo")
        s.add(0, [person(pose=False), person(quality="invalid"), person(),
                  person(1, confirmed=False), person(2), person(3, points=True)])
        a = s.report()["observation_audit"]
        self.assertEqual(a["person_samples"], 6)
        self.assertEqual(a["outcomes"], dict(pose_missing=1, quality_rejected=1,
            unassigned=1, awaiting_confirmation=1, no_relative_points=1, with_points=1))
        self.assertEqual(len(s.samples[3]["left_elbow"]), 1)

    def test_boundary(self):
        for fps, disabled in [(None, False), (9.99, True), (10, False), (14.985, False)]:
            s = MovementSession("test", fps)
            self.assertEqual(s.report()["observation_audit"]["slow_below_minimum"], disabled)

    def test_scene_excluded(self):
        s = MovementSession("case")
        s.add(0, [person(1)], scene="near_black")
        self.assertEqual(s.report()["observation_audit"]["person_samples"], 0)

    def test_clock(self):
        self.assertNotIn("observation_audit", MovementSession("case").report(False))

    def test_snapshot(self):
        s = MovementSession("test")
        s.add(0, [person(1, points=True)])
        old = s.report()["observation_audit"]
        s.add(.1, [person(1, points=True)])
        self.assertEqual(old["outcomes"]["with_points"], 1)
        self.assertEqual(s.report()["observation_audit"]["person_samples"], 2)


class TestCache(unittest.TestCase):
    def test_phase_reasons(self):
        from scripts.audit_arm_cache import inspect
        for values, key in [
            ([10]*4+[120]*4+[10]*2, "accepted"),
            ([10]*2+[120]*4+[10]*2, "short_phase"),
            ([10]*70+[120]*4+[10]*2, "long_cycle"),
            ([10]*4+[120]*4+[None]+[10]*2, "broken_before_return"),
            ([10]*4+[120]*4, "ended_before_return"),
        ]:
            self.assertEqual(inspect([(i, i/10, x) for i, x in enumerate(values)])[key], 1)
