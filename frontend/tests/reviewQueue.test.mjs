import test from 'node:test'
import assert from 'node:assert/strict'
import { buildQueue, filterQueue } from '../src/components/reviewQueue.ts'

const report = { tracks: [
  { track_id: 2, events: [{event_id:'b', start_seconds:20}] },
  { track_id: 4, events: [], slow_elbow_reviews: [{event_id:'a', start_seconds:17}] },
  { track_id: 5, events: [] }
] }
const items = buildQueue(report)
const notes = { b: { decision: 'Supported' } }
test('chronological order preserves track and source', () => {
  assert.deepEqual(items.map(e => [e.owner,e.source]), [['4','Experimental'],['2','Standard']])
  assert.equal(report.tracks[1].events.length, 0)
})
test('unreviewed items default to pending', () => {
  assert.deepEqual(filterQueue(items, notes, '', '', 'Pending'), [items[0]])
})
test('track, type and decision filters intersect', () => {
  assert.deepEqual(filterQueue(items, notes, '2','Standard','Supported'), [items[1]])
  assert.deepEqual(filterQueue(items, notes, '4','Standard',''), [])
  assert.deepEqual(filterQueue(items, notes, '5','',''), [])
})
test('empty runs have no review items', () => assert.deepEqual(buildQueue({tracks:[]}), []))
