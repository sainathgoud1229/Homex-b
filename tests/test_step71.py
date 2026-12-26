"""Exercise the endpoint with isolated camera, model, socket and storage doubles."""
import asyncio
import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from scripts.check_return71 import rest, compare

class ReturnTest(unittest.TestCase):
    def test_first_rest(self):
        self.assertEqual(rest({4:45,5:28,6:25},10,.4),.5)

    def test_gap_before_rest(self):
        self.assertIsNone(rest({4:45,6:28,7:25},10,.4))

    def test_reversal(self):
        self.assertIsNone(rest({4:45,5:65,6:28,7:25},10,.4))

    def test_single_sample(self):
        self.assertIsNone(rest({4:25},10,.4))

    def test_unique_match(self):
        refs=[dict(id=i,return_s=.5) for i in range(2)]
        self.assertEqual(compare({4:25,5:25},10,[(0,.2,.4)],refs)['matched'],1)


class Disconnected(Exception):
    pass


class StreamTest(unittest.TestCase):
    def simulate(self,frames,ending):
        names=['cv2','numpy','src.analytics.frame_quality','src.analytics.shared_session',
               'fastapi','backend.app.config','backend.app.storage.session_repository',
               'src.vision.pose_pipeline','src.analytics.posture_estimator',
               'src.analytics.session_movement','src.vision.multi_person_pipeline',
               'backend.app.storage.reviews']
        mods={name:MagicMock() for name in names}
        cv,_,quality,_,api,_,db,_,_,sessions,models,_=[mods[n] for n in names]
        api.WebSocketDisconnect=Disconnected
        api.APIRouter.return_value.websocket.return_value=lambda f:f
        db.create_session.return_value={'session_id':'test'}
        db.get_session.return_value={'metadata':{}}
        cv.imdecode.return_value.shape=(100,100,3)
        cv.imencode.return_value=(True,MagicMock())
        quality.scene_flag.return_value=None
        movement=sessions.MovementSession.return_value
        movement.times=[]
        movement.samples={}
        movement.add.side_effect=lambda t,*args,**kwargs:movement.times.append(t)
        models.MultiPersonPosePipeline.return_value.process_frame.return_value=(
            None,[],dict(detected_persons=0,person_detected=False,successful_poses=0))
        sock=AsyncMock()
        sock.headers={}
        sock.query_params={'movement':'1'}
        sock.receive_bytes.side_effect=[b'frame']*frames+[ending]
        with patch.dict(sys.modules,mods):
            path=Path(__file__).resolve().parents[1]/'backend/app/api/live.py'
            app=runpy.run_path(str(path))
            asyncio.run(app['live_monitoring'](sock))
        self.assertEqual(sock.send_bytes.await_count,frames)
        return db.update_session.call_args.kwargs

    def test_interrupted(self):
        result=self.simulate(3,Disconnected())
        self.assertEqual(result['metadata']['frames_processed'],3)
        self.assertEqual(result['metadata']['close_reason'],'client_disconnected')

    def test_normal(self):
        result=self.simulate(2,b'')
        self.assertEqual(result['metadata']['frames_processed'],2)
        self.assertEqual(result['metadata']['close_reason'],'movement_review_finished')

    def test_error(self):
        result=self.simulate(2,ValueError('invalid frame'))
        self.assertEqual(result['metadata']['frames_processed'],2)
        self.assertEqual(result['status'],'failed')

    def test_initial_disconnect(self):
        self.assertEqual(self.simulate(0,Disconnected())['metadata']['frames_processed'],0)
