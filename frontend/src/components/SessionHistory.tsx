import { useEffect, useRef, useState } from 'react'
import { deleteRun, loadReviews, type ReviewNote, getHistory, getVideoJob, type HistoryRun, type VideoJobResponse } from '../services/videoApi'

export default function SessionHistory({ busy, open, removed }: {
  busy: boolean
  removed: (id: string) => void
  open: (job: VideoJobResponse) => void
}) {
  const active = useRef(true)
  useEffect(() => {
    active.current = true
    return () => { active.current = false }
  }, [])
  const [rows, setRows] = useState<HistoryRun[]>([])
  const [query, setQuery] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [visible, setVisible] = useState('')
  const [saved, setSaved] = useState<Record<string, ReviewNote>>({})
  async function view(id: string) {
    setError('')
    setPending(true)
    try {
      setSaved((await loadReviews(id)).notes)
      setVisible(id)
    } catch {
      setError('Could not load saved decisions.')
    } finally { setPending(false) }
  }

  async function remove(row: HistoryRun) {
    const files = !!row.job_id || row.missing_files
    const scope = files ? 'the local upload copy, generated results and saved decisions'
      : 'the session record and decisions only. Any older media files remain on disk'
    if (!window.confirm('Delete ' + row.session_id + '? This permanently removes ' + scope +
      '. Original source files and exported downloads remain.')) return
    setPending(true)
    setError('')
    try {
      await deleteRun(row.session_id, files)
      setRows(old => old.filter(r => r.session_id !== row.session_id))
      setVisible('')
      setSaved({})
      removed(row.session_id)
    } catch {
      setError('Deletion incomplete. Close playback, refresh history and retry. Some files may already be removed.')
    } finally { setPending(false) }
  }
  const filtered = rows.filter(r => [r.shared_session_id, r.session_id, r.original_filename ?? '']
    .some(v => v.toLowerCase().includes(query.trim().toLowerCase())))

  async function load(job?: string) {
    setPending(true)
    setError('')
    try {
      if (job) {
        const result = await getVideoJob(job)
        if (active.current) open(result)
      }
      else setRows(await getHistory())
    } catch {
      setError(job ? 'Cannot reopen this recording. Refresh history and check the local files.'
        : 'Cannot load history. Check the local backend.')
    } finally {
      setPending(false)
    }
  }

  return <details className="video-output-panel scarb-review"
    onToggle={e => { if (e.currentTarget.open) void load() }}>
    <summary style={{cursor:'pointer'}}>Session history · recent local runs</summary>
    <p>Last 100 sessions. Save decisions before switching recordings.
      Live sessions and uploads before Step 47.2 have no saved video replay.</p>
    <div className="posture-timeline-toolbar">
      <input aria-label="Search sessions" placeholder="Session ID or filename" value={query}
        onChange={e => setQuery(e.target.value)} />
      <button type="button" className="video-secondary-button" disabled={pending} onClick={() => void load()}>Refresh history</button>
    </div>
    {error && <p role="alert">{error}</p>}
    {pending ? <p role="status">Loading…</p> : !filtered.length && !error ? <p>No matching sessions.</p> : null}
    <div style={{maxHeight:320, overflow:'auto'}}>
      {filtered.map(r => <article key={r.session_id}>
        <strong>{r.source_type === 'live_camera' ? 'Live camera' : r.original_filename || 'Upload'}</strong>
        <p>{new Date(r.created_at).toLocaleString()} · {r.status} · Run {r.session_id} · Shared {r.shared_session_id}</p>
        {r.job_id ? <button type="button" disabled={pending || busy} className="video-secondary-button"
          onClick={() => void load(r.job_id!)}>Open recording</button>
          : <span>{r.missing_files ? 'Some result files are missing' : 'Metadata only'}</span>}
        <button type="button" className="video-secondary-button" disabled={pending}
          onClick={() => visible === r.session_id ? setVisible('') : void view(r.session_id)}>
          {visible === r.session_id ? 'Hide decisions' : 'Saved decisions'}
        </button>
        {['completed','closed','failed'].includes(r.status) &&
          <button type="button" className="video-secondary-button" disabled={pending || busy}
            onClick={() => void remove(r)}>Delete run</button>}
        {visible === r.session_id && (Object.keys(saved).length ? Object.entries(saved).map(([id, n]) =>
          <p key={id}>Track {n.track_id} · {n.body_region} · {n.start_time} – {n.end_time} · {n.decision} · {n.note}</p>
        ) : <p>No saved decisions.</p>)}
      </article>)}
    </div>
  </details>
}
