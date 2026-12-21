import type { PostureInterval } from '../services/videoApi'

export function gaps(spans: [number, number][], duration: number) {
  const result: [number, number][] = []
  let cursor = 0
  for (const [start, end] of [...spans].sort((a,b) => a[0]-b[0])) {
    if (end <= start || end <= cursor || start >= duration) continue
    if (start > cursor + 1e-6) result.push([cursor, start])
    cursor = Math.max(cursor, end)
  }
  if (duration > cursor + 1e-6) result.push([cursor, duration])
  return result
}

export function postureCounts(rows: PostureInterval[], id: number | undefined) {
  let confirmed = 0, unknown = 0, tentative = 0, unavailable = 0, review = 0
  for (const row of rows) {
    if (row.track_id !== id) continue
    const n = row.frame_count
    switch (row.hand_raise_status) {
      case 'track_unavailable': unavailable += n; break
      case 'track_tentative': tentative += n; break
      case 'pose_requires_review': review += n; break
      default:
        confirmed += n
        if (row.hand_raise_status === 'unknown') unknown += n
    }
  }
  return {confirmed, unknown, tentative, unavailable, review}
}
