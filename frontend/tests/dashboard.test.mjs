import {test} from 'node:test'
import assert from 'node:assert/strict'
import {overviewRows,pendingCounts} from '../src/services/dashboard.ts'
test('only finished sessions can be opened and missing files cannot replay',()=>{
 const rows=overviewRows([{status:'closed'},{status:'processing'},{status:'completed',job_id:'a'},{status:'completed',job_id:'b',missing_files:true}])
 assert.equal(rows.finished.length,3)
 assert.equal(rows.replays.length,1)
})
test('limit recent list without changing counts',()=>{
 const rows=overviewRows(Array(9).fill({status:'completed'}))
 assert.equal(rows.finished.length,9)
 assert.equal(rows.recent.length,5)
})
const report={session_id:'a',tracks:[{events:[{event_id:'a'}],slow_elbow_reviews:[{event_id:'b'}]}]}
test('experimental suggestions and standard candidates stay separate',()=>{
 assert.deepEqual(pendingCounts('a',report,{a:{decision:'Dismissed'}}),{standard:0,experimental:1})
})
test('reject reports for other sessions or unverified clocks',()=>{
 assert.throws(()=>pendingCounts('b',report,{}))
 assert.throws(()=>pendingCounts('a',{...report,warning:'clock'},{}))
})
