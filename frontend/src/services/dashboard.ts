import type { HistoryRun, ReviewNote } from './videoApi'
import type { Report } from '../components/MovementReview'

export function overviewRows(history: HistoryRun[]) {
  const finished = history.filter(r => r.status === 'completed' || r.status === 'closed')
  const replays = finished.filter(r => r.job_id && !r.missing_files)
  return { finished, replays, recent: finished.slice(0,5) }
}

export function pendingCounts(sid:string, report:Report, notes:Record<string, ReviewNote>) {
  if (report.session_id !== sid || report.warning) throw new Error('Unverified report')
  const pending = (item:{event_id:string}) => (notes[item.event_id]?.decision ?? 'Pending') === 'Pending'
  return report.tracks.reduce((sum,t) => ({
    standard: sum.standard + t.events.filter(pending).length,
    experimental: sum.experimental + (t.slow_elbow_reviews ?? []).filter(pending).length,
  }), {standard:0, experimental:0})
}
