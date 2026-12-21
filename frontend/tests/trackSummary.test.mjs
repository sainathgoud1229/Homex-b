import test from 'node:test'
import assert from 'node:assert/strict'
import {summaryMetrics,trackCsv} from '../src/components/trackSummary.ts'

const track = {analysable_seconds:10, unavailable_seconds:20, occupied_seconds:5,
  events:[{start_seconds:0,end_seconds:4},{start_seconds:2,end_seconds:5}],
  slow_elbow_reviews:[{}],events_per_minute:12}
test('preserves overlap-adjusted duration and separate experimental count',()=>{
  const m=summaryMetrics(track)
  assert.deepEqual([m.occupied_seconds,m.standard,m.experimental,m.rate],[5,2,1,12])
})
test('unsupported tracks have no measured event count or occupied duration',()=>{
  const m=summaryMetrics({...track,analysable_seconds:0,events:[]})
  assert.deepEqual([m.standard,m.rate,m.occupied_seconds,m.experimental],[null,null,null,1])
})
test('observed zero remains numeric and absent data remains unavailable',()=>{
  const m=summaryMetrics({...track,events:[],occupied_seconds:0,events_per_minute:0})
  assert.deepEqual([m.standard,m.rate,m.occupied_seconds],[0,0,0])
  assert.equal(summaryMetrics().analysis_status,'unavailable')
})
test('CSV distinguishes missing values from zero and includes both identifiers',()=>{
  const row={track_id:4,confirmed:10,unknown:1,tentative:2,unavailable:0,review:1}
  const [,a,b]=trackCsv('S-1','PS2-1',[{...row,...summaryMetrics(track)},{...row,...summaryMetrics()}]).split('\r\n')
  assert.equal(a,'S-1,PS2-1,4,10,1,2,0,1,10,20,5,2,1,12,analysed')
  assert.equal(b,'S-1,PS2-1,4,10,1,2,0,1,,,,,,,unavailable')
})
