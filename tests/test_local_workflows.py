"""Local acceptance checks with isolated storage and no camera or network."""
from contextlib import ExitStack
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.api import video
from backend.app.services import video_service as service
from backend.app.storage import history, reviews, session_repository
from src.analytics.session_movement import MovementSession
from src.analytics.shared_session import link_report


def person(*, visible=True, inside=True, x=20):
    return dict(track_id=1, track_confirmed=True, pose_available=True, quality={'quality_status':'valid'},
                landmarks=[dict(landmark_name='left_shoulder', x=10, y=50, observable=True),
                           dict(landmark_name='right_shoulder', x=70, y=50, observable=True),
                           dict(landmark_name='left_wrist', x=x, y=50, observable=visible,
                                inside_frame=inside, visibility=float(visible), presence=.9)])


class MovementChecks(unittest.TestCase):
    def test_unknown_does_not_become_zero(self):
        m = MovementSession('check', 10)
        m.add(0, [person(visible=False)])
        m.add(.1, [person(visible=False)])
        m.add(.2, [person(visible=False, inside=False)])
        track = m.report()['tracks'][0]
        for field in ('candidate_count', 'occupied_seconds', 'events_per_minute'):
            self.assertIsNone(track[field])
        wrist = track['regions']['left_wrist']
        self.assertIsNone(wrist['event_count'])
        self.assertEqual(wrist['unavailable_seconds'], .3)
        self.assertEqual(wrist['visibility_flags'], [
            dict(reason='possible_occlusion', start_seconds=0, end_seconds=.2),
            dict(reason='outside_frame', start_seconds=.2, end_seconds=.3)])

    def test_interruption_is_not_occlusion(self):
        m = MovementSession('test')
        for t in (0, 2):
            m.add(t, [person(visible=False)])
        flags = m.report()['tracks'][0]['regions']['left_wrist']['visibility_flags']
        self.assertEqual(len(flags), 2)
        self.assertEqual(flags[0]['end_seconds'], .25)

    def test_visible_stillness_and_unobserved_region(self):
        m = MovementSession('test', 24)
        for i in range(193):
            m.add(i/24, [person()])
        track = m.report()['tracks'][0]
        self.assertEqual(track['regions']['left_wrist']['event_count'], 0)
        self.assertIsNone(track['regions']['right_wrist']['event_count'])
        self.assertEqual(track['candidate_count'], 0)

    def test_observation_record(self):
        m = MovementSession('test', 24)
        for i in range(193):
            m.add(i/24, [person(x=20+30*math.sin(i*math.pi/8))])
        report = link_report(m.report(), 'DEMO-1')
        track = report['tracks'][0]
        event, = track['events']
        self.assertEqual(event['shared_session_id'], 'DEMO-1')
        self.assertEqual(event['movement_description'], 'Candidate repeated left wrist movement')
        self.assertEqual(event['evidence_seconds'], event['start_seconds'])
        self.assertAlmostEqual(event['frequency_hz'], 1.5)
        self.assertAlmostEqual(track['events_per_minute'], 60 / track['analysable_seconds'])
        self.assertAlmostEqual(track['occupied_seconds'], event['duration_seconds'], places=5)
        self.assertEqual(event['observability_status'], 'observable')
        self.assertTrue(event['review_required'])
        self.assertIn(event['confidence_label'], ['Low','Medium','High'])
        for key in ('start_time','end_time'):
            self.assertRegex(event[key], r'^\d{2}:\d{2}:\d{2}\.\d{3}$')


class LocalUpload(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.object(session_repository,'SESSION_DB_PATH',self.root/'test.sqlite3'))
        stack.enter_context(patch.object(service, 'JOBS', {}))
        for mod in (service, video, reviews, history):
            for key in ('UPLOAD_DIR','RESULTS_DIR'):
                if hasattr(mod,key):
                    stack.enter_context(patch.object(mod,key,self.root/key))
        self.client = stack.enter_context(TestClient(app))

    def upload(self, name, data):
        return self.client.post('/api/v1/videos?multi_person=true',
                                data={'shared_session_id':'CHECK-1'}, files={'file':(name,data)})

    def test_reject_before_processing(self):
        self.assertEqual(self.client.get('/health').status_code, 200)
        self.assertEqual(self.upload('empty.mp4', b'').status_code, 400)
        self.assertEqual(self.upload('bad.txt', b'test').status_code, 400)
        self.assertEqual(self.client.get('/api/v1/observation-history').json(), [])

    def test_failed_job_removes_only_its_files(self):
        original = self.root/'source.mp4'
        original.write_bytes(b'original')
        def broken(**args):
            Path(args['output_video']).write_bytes(b'partial')
            raise ValueError('simulated decode failure')
        with patch('src.analytics.tracked_upload.process_tracked_video', side_effect=broken):
            response = self.upload('source.mp4', original.read_bytes())
        self.assertEqual(response.status_code, 202)
        data = response.json()
        row = self.client.get('/api/v1/videos/'+data['job_id']).json()
        self.assertEqual(row['status'], 'failed')
        self.assertIn('simulated decode failure',row['error'])
        self.assertFalse(list(service.UPLOAD_DIR.iterdir()))
        self.assertFalse(list(service.RESULTS_DIR.iterdir()))
        self.assertEqual(original.read_bytes(), b'original')
        self.assertEqual(self.client.delete('/api/v1/sessions/'+data['session_id']+'?scope=record').status_code,200)

    def test_positive_control_upload_evidence_review_and_deletion(self):
        """Use deterministic poses to test everything downstream of inference."""
        import cv2
        import numpy as np
        from src.analytics.session_movement import source_clock_ok

        class Control:
            def __init__(self, *args):
                self.frame = 0

            def process_frame(self, image):
                observation = person(x=40+25*math.sin(self.frame*math.pi/8))
                self.frame += 1
                observation['posture'] = dict(hand_raise_status='unknown', left_arm='unknown',
                                               right_arm='unknown')
                for point, index in zip(observation['landmarks'], (11,12,15)):
                    point['landmark_index'] = index
                return image, [observation], dict(detected_persons=1, successful_poses=1,
                                                  unprocessed_detections=0)

        path = self.root/'fixture.mp4'
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*'mp4v'), 24, (160,120))
        self.assertTrue(writer.isOpened())
        try:
            image = np.random.default_rng(0).integers(0,256,(120,160,3),dtype=np.uint8)
            for _ in range(193):
                writer.write(image)
        finally:
            writer.release()
        with patch('src.vision.multi_person_pipeline.MultiPersonPosePipeline', Control):
            created = self.upload(path.name, path.read_bytes()).json()
        url = '/api/v1/videos/' + created['job_id']
        sid = created['session_id']
        job = self.client.get(url).json()
        self.assertEqual(job['status'], 'completed', job.get('error'))
        files = job['result_urls']
        for endpoint in files.values():
            self.assertEqual(self.client.get(endpoint).status_code, 200)
        self.assertTrue(source_clock_ok(service.RESULTS_DIR/created['job_id']/'annotated_video.mp4', 24, 193))
        report = self.client.get(files['movement']).json()
        self.assertEqual(report['clock'], 'source_verified')
        event, = report['tracks'][0]['events']
        self.assertEqual(event['shared_session_id'], 'CHECK-1')
        self.assertLess(event['start_seconds'], event['end_seconds'])
        self.assertLessEqual(event['end_seconds'], 193/24)
        self.assertEqual(self.client.get(files['annotated_video'],headers={'Range':'bytes=0-99'}).status_code,206)
        endpoint = '/api/v1/sessions/' + sid
        decision = dict(decision='Corrected',note='Check the first visible frame')
        edits = dict(revision=0, notes={event['event_id']: decision})
        self.assertEqual(self.client.post(endpoint+'/reviews', json=edits).status_code, 200)
        self.assertEqual(self.client.post(endpoint+'/reviews', json=edits).status_code, 409)
        self.assertEqual(self.client.get(endpoint+'/reviews').json()['notes'][event['event_id']]['decision'], 'Corrected')
        self.assertEqual(self.client.get(files['movement']).json(), report)
        self.assertEqual(self.client.delete(endpoint+'?scope=record-and-files').status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertTrue(path.is_file())
        self.assertFalse(list(service.UPLOAD_DIR.iterdir()))
        self.assertFalse(list(service.RESULTS_DIR.iterdir()))
