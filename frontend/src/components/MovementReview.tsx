import { loadReviews, saveReviews } from '../services/videoApi'
import { useEffect, useState } from 'react'
import './MovementReview.css'

interface Candidate {
  event_id: string
  missing_frames?: number
  body_region: string
  movement_description: string
  start_seconds: number
  end_seconds: number
  start_time: string
  end_time: string
  duration_seconds: number
  frequency_hz: number
  cycle_count: number
  confidence_label: string
  observability_status: string
}
type Span = [number, number]
interface Region {
  observed_frames: number
  analysable_seconds: number
  event_count: number
  intervals: Span[]
}
interface Track {
  track_id: number
  analysable_seconds: number
  unavailable_seconds: number
  occupied_seconds: number
  events_per_minute: number | null
  analysable_intervals: Span[]
  events: Candidate[]
  slow_elbow_reviews?: Candidate[]
  regions: Record<string, Region>
}
export interface Report {
  frames: number
  session_id: string
  shared_session_id?: string
  duration_seconds: number
  tracks: Track[]
  warning?: string
}
interface Note { decision: string; note: string }
const reviewItems = (t: Track) => [...t.events, ...(t.slow_elbow_reviews ?? [])]
const label = (s: string) => s.replace(/_/g, ' ')
const sec = (v: number) => v.toFixed(2) + ' s'

export default function MovementReview({ report, track, seek }: {
  report: Report
  track: string
  seek: (time: number) => void
}) {
  const [notes, setNotes] = useState<Record<string, Note>>({})
  const [revision, setRevision] = useState<number | null>(null)
  const [saving, setSaving] = useState(false)
  const [dirty, setDirty] = useState(false)
  const [message, setMessage] = useState('Loading saved decisions…')
  useEffect(() => {
    let active = true
    loadReviews(report.session_id).then(saved => {
      if (!active) return
      setNotes(saved.notes)
      setRevision(saved.revision)
      setMessage(saved.saved_at ? 'Saved locally · ' + new Date(saved.saved_at).toLocaleString() : '')
    }).catch(() => { if (active) setMessage('Cannot load decisions. Reopen this run before editing.') })
    return () => { active = false }
  }, [report.session_id])

  async function save() {
    if (revision === null || saving || !dirty) return
    if (Object.values(notes).some(n => n.decision === 'Corrected' && !n.note.trim())) {
      setMessage('Describe each correction before saving.')
      return
    }
    setSaving(true)
    try {
      const saved = await saveReviews(report.session_id, revision, notes)
      setRevision(saved.revision)
      setDirty(false)
      setMessage('Saved locally · ' + new Date(saved.saved_at ?? Date.now()).toLocaleString())
    } catch {
      setMessage('Save failed. Export your changes, then reopen the run to check for conflicts.')
    } finally {
      setSaving(false)
    }
  }
  const data = report.tracks.find(row => String(row.track_id) === track)
  const duration = report.duration_seconds || 1
  const position = (a: number, b: number) => ({
    left: (100*a/duration) + '%', width: (100*(b-a)/duration) + '%',
  })
  function download() {
    const reviews = report.tracks.flatMap(t => reviewItems(t).flatMap(e => notes[e.event_id]
      ? [{ event_id: e.event_id, track_id: t.track_id, shared_session_id: report.shared_session_id ?? report.session_id, ...notes[e.event_id] }] : []))
    if (reviews.some(row => row.decision === 'Corrected' && !row.note.trim())) {
      window.alert('Describe the correction in the reviewer note before export.')
      return
    }
    const payload = { machine_output: report, reviewer_entries: reviews }
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }))
    link.download = 'movement-' + report.session_id + '.json'
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(link.href), 3000)
  }
  return <section className="scarb-review">
    <div className="video-output-heading">
      <div><h3>Repeated movement candidates</h3><p>Run {report.session_id} · Shared session {report.shared_session_id ?? report.session_id}</p></div>
      <button type="button" className="video-download-button" disabled={revision === null && !!report.tracks.some(t => reviewItems(t).length)} onClick={download}>Export all tracks + notes</button>
    </div>
    {report.tracks.some(t => reviewItems(t).length > 0) && <div className="posture-timeline-toolbar">
      <button type="button" className="video-secondary-button" disabled={!dirty || saving} onClick={save}>
        {saving ? 'Saving…' : 'Save decisions'}
      </button>
      <span role="status">{message}</span>
    </div>}
    {report.warning ? <p role="alert">{report.warning}</p> : !data ?
      <p>{report.tracks.length ? 'Select a review track to see its movement summary.' : 'No assigned track. Movement unavailable.'}</p> :
      <>
        <p>Track {track} · {data.analysable_seconds ? data.events.length + ' regional candidates' : 'Insufficient continuous observation'}
          {' · '}{sec(data.occupied_seconds)} occupied · {data.events_per_minute?.toFixed(2) ?? '—'} candidates per analysable minute</p>
        {!!data.slow_elbow_reviews?.length && <button type="button" className="video-secondary-button"
          onClick={() => document.getElementById('slow-' + data.slow_elbow_reviews?.[0]?.event_id)?.focus()}>
          Review slow elbow movement ({data.slow_elbow_reviews.length})
        </button>}
        <p>{sec(data.analysable_seconds)} analysable in at least one region · {sec(data.unavailable_seconds)} unavailable for analysis.
          Overlap counts once for time. Each region counts separately for events.</p>
        <p>Teal = analysable · amber = candidate · grey = unavailable or too short. Select a candidate to review the video.</p>
        {Object.entries(data.regions).map(([name, region]) =>
          <div key={name} className="scarb-band">
            <span>{label(name)}</span>
            <div className="scarb-strip">
              {region.intervals.map(([a,b]) => <i key={a} style={position(a,b)} />)}
              {data.events.filter(e => e.body_region === name).map(e =>
                <button type="button" key={e.event_id} aria-label={'Review ' + label(name) + ' at ' + e.start_time}
                  style={position(e.start_seconds,e.end_seconds)} onClick={() => seek(e.start_seconds)} />)}
            </div>
            <span>{region.analysable_seconds ? sec(region.analysable_seconds) + ' · ' + region.event_count + ' candidates'
              : region.observed_frames ? 'Insufficient support' : 'Not observable'}</span>
          </div>)}
        {data.analysable_seconds > 0 && !data.events.length && <p>No standard candidates detected during continuous intervals.</p>}
        {!!data.slow_elbow_reviews?.length && <p>Experimental slow elbow review · excluded from standard counts and rates.
          Check both arms and any tracking gaps before accepting a cycle.</p>}
        {!!reviewItems(data).length && <p>Confidence describes signal consistency and is experimental. Verify each event and track visually.
          Save decisions locally before leaving this page.</p>}
        {reviewItems(data).map(e => {
          const note = notes[e.event_id] ?? { decision: 'Pending', note: '' }
          const update = (value: Partial<Note>) => {
            setNotes(old => ({ ...old, [e.event_id]: { ...note, ...value } }))
            setDirty(true)
            setMessage('Unsaved changes · save decisions before leaving')
          }
          return <article key={e.event_id} tabIndex={-1} id={'slow-' + e.event_id}>
            <strong>{e.movement_description}</strong>
            {e.missing_frames !== undefined && <p>Experimental · {e.missing_frames} frames without paired elbow observations · verify visually</p>}
            <p>{e.start_time} – {e.end_time} · {sec(e.duration_seconds)} · {e.frequency_hz.toFixed(2)} Hz · {e.cycle_count} cycles
              {' · '}{e.confidence_label} confidence · {e.observability_status} · review required</p>
            <button className="video-secondary-button" type="button" onClick={() => seek(e.start_seconds)}>Review evidence</button>
            <div className="posture-timeline-toolbar">
              <label>Reviewer decision <select disabled={saving || revision === null} value={note.decision} onChange={ev => update({decision:ev.target.value})}>
                {['Pending','Supported','Dismissed','Corrected','Uncertain'].map(d => <option key={d}>{d}</option>)}
              </select></label>
              <label>Correction or note <input disabled={saving || revision === null} value={note.note} maxLength={1000} onChange={ev => update({note:ev.target.value})} /></label>
            </div>
          </article>
        })}
      </>}
  </section>
}
