import type { Report } from './MovementReview'

type Track = Report['tracks'][number]

export function summaryMetrics(track?: Track) {
  const seconds = track?.analysable_seconds
  const usable = track && seconds !== undefined && seconds > 0
  return {
    seconds,
    unavailable_seconds: track?.unavailable_seconds,
    occupied_seconds: usable ? track.occupied_seconds : null,
    standard: usable ? track.events.length : null,
    experimental: track ? track.slow_elbow_reviews?.length ?? 0 : undefined,
    rate: usable ? track.events_per_minute : null,
    analysis_status: !track ? 'unavailable' : usable ? 'analysed' : 'insufficient_support',
  }
}

export function trackCsv(run:string, shared:string, rows: Array<ReturnType<typeof summaryMetrics> & {
  track_id:number, confirmed:number, unknown:number, tentative:number, unavailable:number, review:number
}>) {
  const header = 'session_id,shared_session_id,track_id,confirmed_frames,unknown_frames,tentative_frames,unavailable_frames,review_frames,analysable_seconds,unavailable_seconds,occupied_seconds,standard,experimental,standard_per_minute,analysis_status'
  const lines = rows.map(t => [run,shared,t.track_id,t.confirmed,t.unknown,t.tentative,t.unavailable,t.review,
    t.seconds,t.unavailable_seconds,t.occupied_seconds,t.standard,t.experimental,t.rate,t.analysis_status].join(','))
  return [header,...lines].join('\r\n')
}
