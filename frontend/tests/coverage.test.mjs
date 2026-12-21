import test from 'node:test'
import assert from 'node:assert/strict'
import { gaps, postureCounts } from '../src/components/coverage.ts'

test('overlapping regions count once and gaps include recording edges', () => {
  assert.deepEqual(gaps([[6,8],[1,4],[3,5],[6,7]],10),[[0,1],[5,6],[8,10]])
})
test('zero support is entirely unavailable', () => assert.deepEqual(gaps([],8),[[0,8]]))
test('adjacent spans do not create gaps', () => assert.deepEqual(gaps([[0,2],[2,5]],5),[]))
test('track isolation and confirmed denominator', () => {
  const rows = ['track_tentative','track_unavailable','pose_requires_review','unknown','both_hands_raised']
    .map(hand_raise_status => ({track_id:4,hand_raise_status,frame_count:3}))
  rows.push({track_id:2,hand_raise_status:'unknown',frame_count:44})
  assert.deepEqual(postureCounts(rows,4),{confirmed:6,unknown:3,tentative:3,unavailable:3,review:3})
})
