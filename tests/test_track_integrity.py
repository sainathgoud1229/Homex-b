import unittest

from src.analytics.session_movement import MovementSession
from src.vision.person_tracker import PersonTracker


def pose(x, elbow, tid=None):
    points = [dict(landmark_name=name, observable=True, x=x+dx, y=50)
              for name, dx in [('left_shoulder', 10), ('right_shoulder', 60),
                               ('left_elbow', elbow)]]
    return dict(track_id=tid, track_confirmed=True, pose_available=True,
                bbox=[x, 0, x+80, 170], quality=dict(quality_status='valid'),
                landmarks=points)


class TrackIntegrity(unittest.TestCase):
    def test_duplicate_is_atomic(self):
        m = MovementSession('check')
        m.add(0, [pose(0, 15, 1)])
        with self.assertRaisesRegex(ValueError, 'Duplicate track'):
            m.add(.1, [pose(0, 15, 1), pose(200, 55, 1)])
        self.assertEqual(m.times, [0])
        self.assertEqual(m.scene_flags, [None])
        self.assertEqual(len(m.samples[1]['left_elbow']), 1)
        self.assertEqual(sum(m.pose_outcomes.values()), 1)
        m.add(.1, [pose(0, 15, 1)])

    def test_order_and_crossing(self):
        t = PersonTracker()
        m = MovementSession('cross', 10)
        for n in range(22):
            a, b = pose(10*n, 15), pose(210-10*n, 55)
            people = [b, a] if n%2 else [a, b]
            t.update_poses(people)
            if n == 0:
                ids = a['track_id'], b['track_id']
                self.assertNotEqual(*ids)
            self.assertEqual((a['track_id'], b['track_id']), ids)
            m.add(n/10, people)
        for tid, expected in zip(ids, [-.4, .4]):
            rows = m.samples[tid]['left_elbow']
            self.assertEqual(len(rows), 20)
            self.assertTrue(all(abs(row[2]-expected)<1e-6 for row in rows))
        self.assertFalse(m.report()['identity_verified'])

    def test_occlusion_splits_evidence(self):
        t = PersonTracker()
        m = MovementSession('missing', 10)
        for i in range(9):
            people = [] if i == 5 else [pose(0, 15)]
            t.update_poses(people)
            if i == 6:
                self.assertEqual(people[0]['track_state'], 'recovered')
            m.add(i/10, people, detections=len(people))
        self.assertEqual(len(m.samples), 1)
        rows = next(iter(m.samples.values()))['left_elbow']
        self.assertEqual([[r[0] for r in run] for run in m._runs(rows)],
                         [[2,3,4],[6,7,8]])

    def test_expired_track(self):
        t = PersonTracker(max_missed_frames=1)
        a = t.update_poses([pose(0, 15)])[0]
        t.update_poses([])
        t.update_poses([])
        b = t.update_poses([pose(0, 55)])[0]
        self.assertNotEqual(a['track_id'], b['track_id'])
        self.assertFalse(b['track_confirmed'])

    def test_unreliable_pose(self):
        p = pose(0, 15)
        p['quality']['quality_status'] = 'invalid'
        PersonTracker().update_poses([p])
        self.assertIsNone(p['track_id'])
