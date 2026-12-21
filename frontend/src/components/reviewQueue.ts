import type { Report } from './MovementReview'

export const decisions = ['Pending', 'Supported', 'Dismissed', 'Corrected', 'Uncertain']

export function buildQueue(report: Report) {
  return report.tracks.flatMap(t => [
    ...t.events.map(e => ({ ...e, owner: String(t.track_id), source: 'Standard' })),
    ...(t.slow_elbow_reviews ?? []).map(e => ({ ...e, owner: String(t.track_id), source: 'Experimental' })),
  ]).sort((a, b) => a.start_seconds - b.start_seconds || a.event_id.localeCompare(b.event_id))
}

export function filterQueue(items: ReturnType<typeof buildQueue>,
  notes: Record<string, { decision: string }>, track: string, source: string, decision: string) {
  return items.filter(e => (!track || track === e.owner) && (!source || source === e.source)
    && (!decision || decision === (notes[e.event_id]?.decision ?? 'Pending')))
}
