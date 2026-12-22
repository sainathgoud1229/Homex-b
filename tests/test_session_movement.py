import json
import math
import unittest
from unittest.mock import patch

from src.analytics.session_movement import MovementSession, timestamp, length, source_clock_ok


def pose(i, tid=2, moving=True, omit=None, quality='partial', confirmed=True):
    dy = 30*math.sin(i*math.pi/8) if moving else 0
    coords = [('left_shoulder',10,30),('right_shoulder',70,30),
              ('left_wrist',20,60+dy),('right_elbow',70,60+dy)]
    return dict(track_id=tid,track_confirmed=confirmed,pose_available=True,
                quality={'quality_status':quality},
                landmarks=[dict(landmark_name=n,x=x,y=y,observable=n!=omit) for n,x,y in coords])


class TestMovementSession(unittest.TestCase):
    def test_two_regions_overlap_and_track_isolation(self):
        m = MovementSession('demo',24)
        for i in range(193):
            m.add(i/24,[pose(i),pose(i,3,False)])
        a,b=m.report()['tracks']
        self.assertEqual(a['candidate_count'],2)
        self.assertEqual(b['events'],[])
        self.assertEqual(b['events_per_minute'],0)
        self.assertAlmostEqual(a['occupied_seconds'],a['events'][0]['duration_seconds'],places=5)
        self.assertAlmostEqual(a['events_per_minute'],120/a['analysable_seconds'])
        self.assertEqual(len(set(e['event_id'] for e in a['events'])),2)
        self.assertAlmostEqual(a['events'][0]['frequency_hz'],1.5)
        self.assertTrue(all(e['review_required'] for e in a['events']))
        json.dumps(m.report(),allow_nan=False)

    def test_gap_splits(self):
        m=MovementSession('demo',24)
        for i in range(130):
            m.add(i/24,[] if i==65 else [pose(i)])
        t=m.report()['tracks'][0]
        self.assertIsNone(t['events_per_minute'])
        self.assertEqual(t['unavailable_seconds'],130/24)
        self.assertFalse(t['events'])

    def test_independent_observability(self):
        m=MovementSession('demo',24)
        for i in range(193):
            m.add(i/24,[pose(i,omit='left_wrist')])
        t=m.report()['tracks'][0]
        self.assertEqual(t['regions']['left_wrist']['analysable_seconds'],0)
        self.assertEqual(t['regions']['right_elbow']['event_count'],1)

    def test_quality_and_confirmation(self):
        m=MovementSession('demo',24)
        for i in range(193):
            m.add(i/24,[pose(i,quality='review_required'),pose(i,3,confirmed=False)])
        self.assertTrue(all(t['analysable_seconds']==0 for t in m.report()['tracks']))

    def test_live(self):
        m=MovementSession('live')
        for i in range(100):
            m.add(i/10+.002*math.sin(i),[pose(i)])
        t=m.report()['tracks'][0]
        self.assertEqual(t['candidate_count'],2)
        self.assertAlmostEqual(t['events'][0]['frequency_hz'],.625,delta=.03)

    def test_camera_stall(self):
        m=MovementSession('live')
        for i in range(50):
            m.add(i/10+(3 if i>=25 else 0),[pose(i)])
        self.assertEqual(m.report()['tracks'][0]['analysable_seconds'],0)

    def test_clock(self):
        m=MovementSession('demo',24)
        m.add(0,[])
        with self.assertRaises(ValueError):
            m.add(0,[])
        self.assertIn('warning',m.report(False))
        with patch('subprocess.check_output',return_value=json.dumps({
            "frames": [{"best_effort_timestamp_time": t} for t in (0, .04, .08)]
        })):
            self.assertTrue(source_clock_ok('x',25,3))
            with self.assertLogs('src.analytics.session_movement', level='WARNING'):
                self.assertFalse(source_clock_ok('x',30,3))

    def test_intervals(self):
        self.assertEqual(timestamp(3661.125),'01:01:01.125')
        self.assertEqual(length([(1,3),(2,4),(5,6)]),4)
