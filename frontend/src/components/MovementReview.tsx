import SceneQuality, { type SceneCheck } from './SceneQuality'
import { buildQueue, decisions, filterQueue } from './reviewQueue'
import { loadReviews, saveReviews } from '../services/videoApi'
import { useEffect, useState } from 'react'
import './MovementReview.css'

interface Candidate {
  scene_flags?: string[]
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
  event_count: number | null
  visibility_flags?: { start_seconds: number; end_seconds: number; reason: string }[]
  intervals: Span[]
}
interface Track {
  track_id: number
  analysable_seconds: number
  unavailable_seconds: number
  occupied_seconds: number | null
  events_per_minute: number | null
  analysable_intervals: Span[]
  events: Candidate[]
  slow_elbow_reviews?: Candidate[]
  regions: Record<string, Region>
}
export interface Report {
  scene_quality?: SceneCheck
  observation_audit?: {
    person_samples: number
    outcomes: Record<string, number>
    slow_below_minimum: boolean
  }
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

export default function MovementReview({ report, track, seek, playhead, onDirty }: {
  onDirty?: (dirty: boolean) => void
  playhead?: number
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
      onDirty?.(false)
      setMessage('Saved locally · ' + new Date(saved.saved_at ?? Date.now()).toLocaleString())
    } catch {
      setMessage('Save failed. Export your changes, then reopen the run to check for conflicts.')
    } finally {
      setSaving(false)
    }
  }
  const [owner, setOwner] = useState('')
  const [source, setSource] = useState('')
  const [decision, setDecision] = useState('')
  useEffect(() => {
    if (!onDirty || !dirty) return
    function warn(event: BeforeUnloadEvent) {
      event.preventDefault()
      event.returnValue = true
    }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty, onDirty])
  const items = onDirty ? buildQueue(report) : []
  const queue = filterQueue(items, notes, owner, source, decision)
  const standard = items.filter(e => e.source === 'Standard').length
  const pending = filterQueue(items, notes, '', '', 'Pending').length
  const data = report.tracks.find(row => String(row.track_id) === track)
  const [filters, setFilters] = useState<Record<string,string>>({})
  const timeline = playhead !== undefined
  const regionFilter = filters[track] ?? ''
  const visible = data ? reviewItems(data).filter(e => !regionFilter || e.body_region === regionFilter)
    .sort((a,b) => a.start_seconds-b.start_seconds) : []
  const slow = visible.filter(e => e.missing_frames !== undefined)
  const duration = report.duration_seconds || 1
  const position = (a: number, b: number) => ({
    left: (100*a/duration) + '%', width: (100*(b-a)/duration) + '%',
  })
  function exportCsv() {
    const fields = ['session_id','shared_session_id','track_id','event_id','type','body_region','movement_description','start','end',
      'duration_seconds','frequency_hz','cycle_count','confidence','observability','decision']
    const rows = (onDirty ? queue : visible).map(e => [report.session_id, report.shared_session_id ?? report.session_id,
      'owner' in e ? e.owner : track,
      e.event_id, 'source' in e ? String(e.source).toLowerCase() : e.missing_frames === undefined ? 'standard' : 'experimental', e.body_region,
      e.movement_description, e.start_time, e.end_time, e.duration_seconds, e.frequency_hz, e.cycle_count, e.confidence_label,
      e.observability_status, notes[e.event_id]?.decision ?? 'Pending'])
    const csv = [fields, ...rows].map(row => row.map(v =>
      '"' + String(v).replace(/"/g, '""') + '"').join(',')).join('\r\n')
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
    link.download = 'events-' + report.session_id + '-' + (owner || track || 'all') + '.csv'
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(link.href), 3000)
  }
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
      <div><h3>{onDirty ? 'Review queue' : 'Repeated movement candidates'}</h3><p>Run {report.session_id} · Shared session {report.shared_session_id ?? report.session_id}</p></div>
      <button type="button" className="video-download-button" disabled={revision === null && !!report.tracks.some(t => reviewItems(t).length)} onClick={download}>Export all tracks + notes</button>
    </div>
    {report.tracks.some(t => reviewItems(t).length > 0) && <div className="posture-timeline-toolbar">
      <button type="button" className="video-secondary-button" disabled={!dirty || saving} onClick={save}>
        {saving ? 'Saving…' : 'Save decisions'}
      </button>
      <span role="status">{message}</span>
    </div>}
    {!report.warning && <SceneQuality check={report.scene_quality} seek={seek} />}
    {!report.warning && report.observation_audit && <>
      {report.observation_audit.slow_below_minimum &&
        <p>Slow elbow review unavailable for recordings below 10 FPS.</p>}
      <details>
        <summary>Tracking details · {report.observation_audit.person_samples} person observations</summary>
        <p>One observation per processed person per frame after scene exclusions.
          A visible joint may still lack continuous support.</p>
        {Object.entries({
          pose_missing: 'Pose unavailable', quality_rejected: 'Pose quality insufficient',
          unassigned: 'No track assigned', awaiting_confirmation: 'Awaiting track confirmation',
          no_relative_points: 'No usable body-relative points', with_points: 'Usable body-relative points'
        }).map(([key, label]) => <div key={key}>{label} · {report.observation_audit?.outcomes[key] ?? 0}</div>)}
      </details>
    </>}
    {report.warning ? <p role="alert">{report.warning}</p> : onDirty ? <>
      <p>All tracks · {standard} standard candidates · {items.length-standard} experimental suggestions
        {revision !== null && ' · ' + pending + ' pending'}</p>
      <p>Experimental suggestions are excluded from standard rates. Verify the track and any gaps in the recording.
        Your decisions are stored separately from the original analysis.</p>
      {!items.length ? <p>{report.tracks.some(t => t.analysable_seconds > 0)
        ? 'No review items in the analysed intervals. Check Movement Timeline for coverage.'
        : 'Insufficient continuous observation. No review items available.'}</p> :
        <div className="posture-timeline-toolbar">
          <label>Review track <select value={owner} onChange={e => setOwner(e.target.value)}>
            <option value="">All tracks</option>
            {report.tracks.map(t => <option key={t.track_id} value={t.track_id}>
              ID {String(t.track_id).padStart(3,'0')} ({reviewItems(t).length})
            </option>)}
          </select></label>
          <label>Type <select value={source} onChange={e => setSource(e.target.value)}>
            <option value="">All types</option><option>Standard</option><option>Experimental</option>
          </select></label>
          <label>Decision <select value={decision} disabled={revision === null} onChange={e => setDecision(e.target.value)}>
            <option value="">All decisions</option>
            {decisions.map(d => <option key={d}>{d}</option>)}
          </select></label>
          <button type="button" className="video-secondary-button" onClick={exportCsv}
            disabled={!queue.length || revision === null}>Export filtered CSV ({queue.length})</button>
        </div>}
      {!!items.length && !queue.length && <p role="status">No matching events. Change the filters to see other items.</p>}
    </> : !data ?
      <p>{report.tracks.length ? 'Select a review track to see its movement summary.' : 'No assigned track. Movement unavailable.'}</p> :
      <>
        <div className="posture-timeline-toolbar">
          <label htmlFor="movement-region">Body region</label>
          <select id="movement-region" value={regionFilter}
            onChange={e => setFilters({ ...filters, [track]: e.target.value })}>
            <option value="">All regions</option>
            {Object.keys(data.regions).map(k => <option key={k} value={k}>{label(k)}</option>)}
            {!!data.slow_elbow_reviews?.length && <option value="both_elbows">Both elbows · experimental</option>}
          </select>
          <button type="button" className="video-secondary-button" disabled={!visible.length || revision === null}
            onClick={exportCsv}>Export filtered events CSV ({visible.length})</button>
          {timeline && <span>Playback {sec(playhead)} / {sec(duration)}</span>}
        </div>
        <p>Track {track} · All regions · {data.analysable_seconds ? data.events.length + ' regional candidates' : 'Insufficient continuous observation'}
          {' · '}{data.analysable_seconds > 0 && data.occupied_seconds != null ? sec(data.occupied_seconds) : '—'} occupied · {data.events_per_minute?.toFixed(2) ?? '—'} candidates per analysable minute</p>
        {!!slow.length && <button type="button" className="video-secondary-button"
          onClick={() => document.getElementById('slow-' + slow[0].event_id)?.focus()}>
          Review slow elbow movement ({slow.length})
        </button>}
        <p>{sec(data.analysable_seconds)} analysable in at least one region · {sec(data.unavailable_seconds)} unavailable for analysis.
          Overlap counts once for time. Each region counts separately for events.</p>
        {Object.entries(data.regions).some(([name, r]) => (!regionFilter || name === regionFilter) && r.visibility_flags?.length) &&
          <details><summary>Visibility gaps · inspect video</summary>
            <p>These points were unavailable. Confirm possible occlusion visually.</p>
            <div style={{maxHeight:180, overflowY:'auto'}}>
              {Object.entries(data.regions).filter(([name]) => !regionFilter || name === regionFilter)
                .flatMap(([name, r]) => (r.visibility_flags ?? []).map(g =>
                  <button type="button" className="video-secondary-button" key={name + g.start_seconds}
                    onClick={() => seek(g.start_seconds)}>
                    {label(name)} · {label(g.reason)} · {sec(g.start_seconds)} – {sec(g.end_seconds)}
                  </button>))}
            </div>
          </details>}
        <p>Teal = analysable · amber = candidate · grey = unavailable or too short. Select a candidate to review the video.</p>
        {timeline && <p>White line shows playback. Select a teal interval to seek to its start. Purple marks experimental suggestions.</p>}
        {Object.entries(data.regions).filter(([name]) => !regionFilter || regionFilter === name).map(([name, region]) =>
          <div key={name} className="scarb-band">
            <span>{label(name)}</span>
            <div className="scarb-strip">
              {region.intervals.map(([a,b]) => timeline
                ? <button type="button" className="timeline-span" key={a} style={position(a,b)}
                    aria-label={'Seek to ' + label(name) + ' at ' + sec(a)} onClick={() => seek(a)} />
                : <i key={a} style={position(a,b)} />)}
              {data.events.filter(e => e.body_region === name).map(e =>
                <button type="button" key={e.event_id} aria-label={'Review ' + label(name) + ' at ' + e.start_time}
                  style={position(e.start_seconds,e.end_seconds)} onClick={() => seek(e.start_seconds)} />)}
              {timeline && <span className="timeline-cursor" style={{left: Math.min(99.6,100*playhead/duration)+'%'}} />}
            </div>
            <span>{region.analysable_seconds ? sec(region.analysable_seconds) + ' · ' + region.event_count + ' candidates'
              : region.observed_frames ? 'Insufficient support' : 'Not observable'}</span>
          </div>)}
        {timeline && !!slow.length && <div className="scarb-band">
          <span>both elbows</span>
          <div className="scarb-strip">
            {slow.map(e => <button type="button" className="timeline-slow" key={e.event_id}
              aria-label={'Review experimental interval at ' + e.start_time}
              style={position(e.start_seconds,e.end_seconds)} onClick={() => seek(e.start_seconds)} />)}
            <span className="timeline-cursor" style={{left: Math.min(99.6,100*playhead/duration)+'%'}} />
          </div>
          <span>{slow.length} experimental</span>
        </div>}
        {regionFilter && !visible.length && <p>No review items for this region. Check the coverage above.</p>}
        {!regionFilter && data.analysable_seconds > 0 && !data.events.length && <p>No standard candidates detected during continuous intervals.</p>}
        {!!slow.length && <p>Experimental slow elbow review · excluded from standard counts and rates.
          Check both arms and any tracking gaps before accepting a cycle.</p>}
        {!!visible.length && <p>Confidence describes signal consistency and is experimental. Verify each event and track visually.
          Save decisions locally before leaving this page.</p>}
      </>}
    {!report.warning && (onDirty ? queue : visible).map(e => {
          const note = notes[e.event_id] ?? { decision: 'Pending', note: '' }
          const update = (value: Partial<Note>) => {
            setNotes(old => ({ ...old, [e.event_id]: { ...note, ...value } }))
            setDirty(true)
            onDirty?.(true)
            setMessage('Unsaved changes · save decisions before leaving')
          }
          return <article key={e.event_id} tabIndex={-1} id={'slow-' + e.event_id}>
            {'owner' in e && 'source' in e && <p>ID {String(e.owner).padStart(3,'0')} · {String(e.source)} · {label(e.body_region)}</p>}
            <strong>{e.movement_description}</strong>
            {!!e.scene_flags?.length && <p>Low confidence due to image quality · {e.scene_flags.join(', ').replace(/_/g,' ')} · verify visually</p>}
            {e.missing_frames !== undefined && <p>Experimental · {e.missing_frames} frames without paired elbow observations · verify visually</p>}
            <p>{e.start_time} – {e.end_time} · {sec(e.duration_seconds)} · {e.frequency_hz.toFixed(2)} Hz · {e.cycle_count} cycles
              {' · '}{e.confidence_label} confidence · {e.observability_status} · review required</p>
            <button className="video-secondary-button" type="button" onClick={() => seek(e.start_seconds)}>Review evidence</button>
            {revision !== null && <div className="posture-timeline-toolbar">
              <label>Reviewer decision <select disabled={saving || revision === null} value={note.decision} onChange={ev => update({decision:ev.target.value})}>
                {decisions.map(d => <option key={d}>{d}</option>)}
              </select></label>
              <label>Correction or note <input disabled={saving || revision === null} value={note.note} maxLength={1000} onChange={ev => update({note:ev.target.value})} /></label>
            </div>}
          </article>
        })}
  </section>
}
