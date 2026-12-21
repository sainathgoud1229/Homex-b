import { useEffect, useRef, useState } from 'react'
import { getHistory, getResultUrl, getVideoJob, loadReviews,
  type HistoryRun, type ReviewNote, type VideoJobResponse } from '../services/videoApi'
import PostureTimeline from './PostureTimeline'
import './VideoAnalysis.css'
import './MovementReview.css'

import MovementReview, { type Report } from './MovementReview'

import Insights from './Insights'

type Mode = { insight?: 'Observability' | 'Session Reports', onDirty?: (dirty: boolean) => void }

function RecordedResults({ job, seek, insight, onDirty }: Mode & {
  job: VideoJobResponse
  seek: (time: number) => void
}) {
  const [report, setReport] = useState<Report | null>(null)
  const [error, setError] = useState('')
  const url = job.result_urls?.movement
  useEffect(() => {
    if (!url) return
    const controller = new AbortController()
    async function load(path: string) {
      const response = await fetch(getResultUrl(path), { signal: controller.signal })
      if (!response.ok) throw new Error()
      const data: Report = await response.json()
      if (data.session_id !== job.session_id || !Array.isArray(data.tracks)) throw new Error()
      if (!controller.signal.aborted) setReport(data)
    }
    load(url).catch(() => {
      if (!controller.signal.aborted) setError('Cannot verify this movement report. Refresh and reopen the recording.')
    })
    return () => controller.abort()
  }, [url, job.session_id])
  if (insight && (!url || report)) return <Insights mode={insight} report={report} job={job} seek={seek} />
  if (!url) return <p>This recording has posture data only. Choose a multi-person recording for event review.</p>
  if (error) return <p role="alert">{error}</p>
  if (!report) return <p role="status">Loading events…</p>
  return <section className="video-output-panel">
    <MovementReview report={report} track="" seek={seek} onDirty={onDirty} />
  </section>
}

function Recording({ job, insight, onDirty }: Mode & { job: VideoJobResponse }) {
  const player = useRef<HTMLVideoElement>(null)
  const queued = useRef<number | null>(null)
  const [seconds, setSeconds] = useState(0)
  const [error, setError] = useState('')
  const files = job.result_urls

  function seek(time: number) {
    const video = player.current
    if (!video) return
    if (video.readyState < 1) {
      queued.current = time
      return
    }
    queued.current = null
    video.pause()
    video.currentTime = Math.min(time, video.duration)
    video.scrollIntoView({ block: 'center' })
    video.focus({ preventScroll: true })
  }

  if (!files?.posture_timeline) return <p role="alert">No posture timeline for this upload.</p>
  return <>
    <section className="video-output-panel">
      <div className="video-output-heading">
        <div><h3>{job.original_filename}</h3>
          <p>{job.metrics?.processed_frames} frames · {job.metrics?.track_count === undefined
            ? 'Single detection · posture only' : job.metrics.track_count + ' track IDs · verify identity visually'}</p>
        </div>
        <a className="video-download-button" download href={getResultUrl(files.annotated_video)}>Download video</a>
      </div>
      <video ref={player} className="video-preview" controls playsInline preload="metadata"
        aria-label="Annotated recording" src={getResultUrl(files.annotated_video)}
        onLoadedMetadata={() => { if (queued.current !== null) seek(queued.current) }}
        onTimeUpdate={e => setSeconds(e.currentTarget.currentTime)}
        onError={() => setError('Video unavailable. Check the saved files and local backend.')} />
      {error && <p role="alert">{error}</p>}
    </section>
    {onDirty || insight ? <RecordedResults insight={insight} job={job} seek={seek} onDirty={onDirty} /> : <PostureTimeline timelineUrl={files.posture_timeline} movementUrl={files.movement}
      tracked={job.metrics?.track_count !== undefined} onSeek={seek} playhead={seconds} />}
  </>
}

function SelectedRun({ row, insight, onDirty }: Mode & { row: HistoryRun }) {
  const [job, setJob] = useState<VideoJobResponse | null>(null)
  const [notes, setNotes] = useState<ReviewNote[] | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    async function read() {
      if (row.job_id) {
        const result = await getVideoJob(row.job_id)
        if (result.session_id !== row.session_id) throw new Error('Session mismatch')
        if (active) setJob(result)
      } else {
        const saved = await loadReviews(row.session_id)
        if (active) setNotes(Object.values(saved.notes).sort((a,b) =>
          (a.start_time ?? '').localeCompare(b.start_time ?? '')))
      }
    }
    read().catch(() => { if (active) setError('Run unavailable. Refresh the list and try again.') })
    return () => { active = false }
  }, [row])
  if (error) return <p role="alert">{error}</p>
  if (job) return <Recording insight={insight} job={job} onDirty={onDirty} />
  if (!notes) return <p role="status">Loading timeline…</p>
  return <section className="video-output-panel scarb-review">
    <h3>Saved decisions · {row.session_id}</h3>
    <p>{row.missing_files ? 'Some result files are missing.' : 'No stored video replay for this session.'}</p>
    {!notes.length && <p>No saved decisions.</p>}
    {notes.map((n,i) => <article key={i}>
      <strong>{n.start_time} – {n.end_time} · Track {n.track_id} · {n.body_region?.replace(/_/g,' ')}</strong>
      <p>{n.decision} {n.note}</p>
    </article>)}
  </section>
}

export default function MovementTimeline({ insight, onDirty, initialSession }: Mode & {initialSession?: string}) {
  const [rows, setRows] = useState<HistoryRun[]>([])
  const [selected, setSelected] = useState<HistoryRun | null>(null)
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    let active = true
    getHistory().then(data => {
      if (!active) return
      const available = data.filter(r => ['closed','completed'].includes(r.status))
      setRows(available)
      if (initialSession && revision === 0) {
        const match = available.find(r => r.session_id === initialSession)
        if (match) setSelected(match)
        else setError('That session is no longer in recent history. Select another recording.')
      }
    }).catch(() => { if (active) setError('Cannot load history. Check the local backend.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [revision,initialSession])
  const matches = rows.filter(r => [r.session_id, r.shared_session_id, r.original_filename ?? '']
    .some(s => s.toLowerCase().includes(query.trim().toLowerCase())))
  function leave() {
    if (!insight && selected && !window.confirm('Switch sessions? Save or export unsaved decisions first.')) return false
    onDirty?.(false)
    return true
  }
  return <div className="video-analysis-page">
    <div className="video-page-heading"><div>
      <div className="eyebrow">SESSION REVIEW</div>
      <h1>{insight ?? (onDirty ? 'Event Review' : 'Movement Timeline')}</h1>
      <p>Choose a completed run from the 100 most recent sessions. Each recording has its own clock.</p>
    </div></div>
    <section className="video-output-panel scarb-review">
      <div className="posture-timeline-toolbar timeline-controls">
        <input aria-label="Search recordings" placeholder="Filename or session ID" value={query}
          onChange={e => setQuery(e.target.value)} />
        <select aria-label="Saved session" disabled={loading} value={selected?.session_id ?? ''}
          onChange={e => {
            if (leave()) setSelected(rows.find(r => r.session_id === e.target.value) ?? null)
          }}>
          <option value="">Select a session</option>
          {rows.filter(r => matches.includes(r) || selected === r).map(r =>
            <option key={r.session_id} value={r.session_id}>
              {r.original_filename || 'Live camera'} · {new Date(r.created_at).toLocaleString()} · {r.shared_session_id} · {r.session_id}
              {r.job_id ? '' : ' · No replay'}
            </option>)}
        </select>
        <button type="button" className="video-secondary-button" disabled={loading} onClick={() => {
          if (!leave()) return
          setSelected(null)
          setRows([])
          setLoading(true)
          setError('')
          setRevision(v => v+1)
        }}>Refresh</button>
      </div>
      {error ? <p role="alert">{error}</p> : <p role="status">{loading ? 'Loading history…'
        : !rows.length ? 'No completed sessions. Process a recording in Video Analysis first.'
        : matches.length + ' matching sessions · Select a recording with replay to seek through it.'}</p>}
    </section>
    {selected && <SelectedRun insight={insight} key={selected.session_id} row={selected} onDirty={onDirty} />}
  </div>
}
