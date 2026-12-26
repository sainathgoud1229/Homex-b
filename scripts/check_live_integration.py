"""Run from the project root. No camera, external server or persistent database."""
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch
from contextlib import nullcontext

sys.path.insert(0, str(Path.cwd()))
import cv2
import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.app.api import live
from backend.app.storage import session_repository as db, reviews
from src.vision import multi_person_pipeline as vision

def check(ok, message):
    if not ok:
        raise RuntimeError(message)

class Fixture:
    def __init__(self, *paths):
        pass

    def process_frame(self, frame):
        return frame, [], dict(person_detected=False, successful_poses=0, detected_persons=0)

def now():
    return time.perf_counter() * 1000

def run(real):
    app=FastAPI()
    app.include_router(live.router, prefix='/api/v1')
    path='/api/v1/live/ws?movement=1&shared_session_id=CHECK612'
    frames=[]
    engine=nullcontext() if real else patch.object(vision,'MultiPersonPosePipeline',Fixture)
    with tempfile.TemporaryDirectory() as tmp, patch.object(db,'SESSION_DB_PATH',Path(tmp)/'test.sqlite3'), engine:
        db.initialize_database()
        reviews.initialize_reviews()
        with TestClient(app) as client:
            with client.websocket_connect(path, headers={'origin':'http://127.0.0.1:5173'}) as ws:
                hello=ws.receive_json()
                check(hello['type']=='connected','Missing connected message')
                session=hello['session_id']
                for i in range(6):
                    start=now()
                    source=np.full((240,320,3),50+15*i,np.uint8)
                    ok,jpeg=cv2.imencode('.jpg',source)
                    check(ok,'JPEG encode failed')
                    sent=now()
                    ws.send_bytes(jpeg.tobytes())
                    msg=ws.receive_json()
                    check(msg['type']=='result' and msg['frame_index']==i and msg['session_id']==session,'Wrong result sequence')
                    duration=msg.get('pipeline_ms')
                    check(isinstance(duration,(int,float)) and math.isfinite(duration) and duration>=0,'Invalid pipeline_ms. Check Step 61.1')
                    image=ws.receive_bytes()
                    end=now()
                    decoded=cv2.imdecode(np.frombuffer(image,dtype=np.uint8),cv2.IMREAD_COLOR)
                    check(decoded is not None and decoded.shape==source.shape,'Invalid JPEG reply')
                    frames.append(dict(capture=start,sent=sent,received=end,pipeline=duration,poses=msg['summary']['poses']))
                ws.send_bytes(b'')
                final=ws.receive_json()
                check(final['type']=='movement','Missing final report')
                r=final['report']
                check(r['session_id']==session and r['shared_session_id']=='CHECK612' and r['frames']==len(frames) and r['clock']=='live_elapsed','Wrong report')
                close=ws.receive()
                check(close['type']=='websocket.close' and close['code']==1000,'Unexpected close')
        saved=db.get_session(session)
        check(saved['status']=='closed' and saved['metadata']['frames_processed']==len(frames),'Session not finalized')
    js="""
import {liveTiming} from './src/components/liveTiming.ts';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const rows=JSON.parse(readFileSync(0,'utf8'));
const result=liveTiming(rows,rows.length,true,1000);
assert.equal(result.paired,6);
assert.equal(result.unpaired,0);
assert.equal(result.pipeline_ms.samples,6);
assert.equal(result.capture_to_jpeg_ms.samples,6);
assert.ok(result.fps>0 && Number.isFinite(result.fps));
assert.equal(result.no_pose_frames,rows.filter(row=>row.poses===0).length);
assert.equal(result.multi_pose_frames,rows.filter(row=>row.poses>1).length);
"""
    subprocess.run(['node','--experimental-strip-types','--input-type=module','-e',js],
                   cwd='frontend',input=json.dumps(frames),text=True,check=True)
    print('PASS |', 'Local ONNX models' if real else 'Fixture', '| 6 paired results, timing summary, report and closed session')

if __name__=='__main__':
    run(False)
    if '--models' in sys.argv:
        run(True)
    print('PASS | Offline WebSocket verification. No webcam or application FPS claim.')
