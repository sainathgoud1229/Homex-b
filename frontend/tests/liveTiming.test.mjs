import test from 'node:test'
import assert from 'node:assert/strict'
import {liveTiming} from '../src/components/liveTiming.ts'
const row = {capture:10,sent:20,received:110,poses:0,pipeline:40}
test('empty or interrupted sessions keep missing measurements unavailable',()=>{
  const r=liveTiming([],1,false,1006)
  assert.deepEqual([r.fps,r.pipeline_ms,r.unpaired,r.report_received],[null,null,1,false])
})
test('capture includes encoding and returns aggregate measurements only',()=>{
  const r=liveTiming([{...row,session_id:'private'}],1,true,1000)
  assert.deepEqual([r.fps,r.capture_to_jpeg_ms.median,r.send_to_jpeg_ms.median,r.pipeline_ms.median],[10,100,90,40])
  assert.equal(JSON.stringify(r).includes('private'),false)
})
test('only gaps strictly above 500 ms count and missing timings do not become zero',()=>{
  const r=liveTiming([row,{...row,received:610,pipeline:undefined,poses:2},{...row,received:1111,pipeline:0,poses:1}],4,false,1006)
  assert.deepEqual([r.gaps_over_500ms,r.longest_interval_ms,r.no_pose_frames,r.multi_pose_frames,r.unpaired],[1,501,1,1,1])
  assert.deepEqual(r.pipeline_ms,{samples:2,median:0,p95:40})
})
