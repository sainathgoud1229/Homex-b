import SceneQuality from './SceneQuality'
import { summaryMetrics, trackCsv } from './trackSummary'
import { useEffect, useState } from 'react'
import { getPostureTimeline, loadReviews, type PostureInterval, type VideoJobResponse } from '../services/videoApi'
import type { Report } from './MovementReview'
import { gaps, postureCounts } from './coverage'
import { buildQueue, decisions } from './reviewQueue'
import './Insights.css'

const time = (v:number) => v.toFixed(2) + ' s'
const id = (n:number) => 'ID ' + String(n).padStart(3,'0')
const percent = (n:number,total:number) => total ? (100*n/total).toFixed(1)+'%' : '—'

function download(name:string, data:string, type:string) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([data], {type}))
  link.download = name
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(link.href), 3000)
}

export default function Insights({ job, report, mode, seek }: {
  job:VideoJobResponse
  report:Report | null
  mode:'Observability' | 'Session Reports'
  seek:(t:number)=>void
}) {
  const [rows,setRows] = useState<PostureInterval[]>([])
  const [reviews,setReviews] = useState<Awaited<ReturnType<typeof loadReviews>> | null>(null)
  const [error,setError] = useState('')
  const [track,setTrack] = useState('')
  const [region,setRegion] = useState('')
  const url = job.result_urls?.posture_timeline
  const sid = job.session_id
  const summary = mode === 'Session Reports'
  useEffect(() => {
    if (!url) return
    const ac = new AbortController()
    Promise.all([getPostureTimeline(url, ac.signal), summary ? loadReviews(sid) : null])
      .then(([data,saved]) => {
        if (ac.signal.aborted) return
        if (!data.length || data.some(r => r.session_id !== sid)) throw new Error()
        setRows(data)
        setReviews(saved)
      }).catch(() => { if (!ac.signal.aborted) setError('Could not verify session data. Refresh and reopen this recording.') })
    return () => ac.abort()
  }, [url,sid,summary])
  if (error) return <p role="alert">{error}</p>
  if (!rows.length) return <p role="status">Loading session data…</p>
  const metrics = job.metrics
  const frames = metrics?.processed_frames ?? report?.frames ?? 0
  const ids = [...new Set(rows.map(r => r.track_id).filter((n): n is number => n !== undefined))]
  const tracks = ids.map(n => {
    const t = report?.tracks.find(v => v.track_id === n)
    return {track_id:n, ...postureCounts(rows,n), ...summaryMetrics(report?.warning ? undefined : t)}
  }).sort((a,b) => b.confirmed-a.confirmed)
  const current = tracks.find(t => String(t.track_id) === track) ?? tracks[0]
  const data = report?.tracks.find(t => t.track_id === current?.track_id)
  const entries = report ? buildQueue(report) : []
  const counts = decisions.map(decision => ({decision, count:entries.filter(e =>
    (reviews?.notes[e.event_id]?.decision ?? 'Pending') === decision).length}))
  const duration = report?.duration_seconds ?? 0
  const breaks = data ? gaps(region ? data.regions[region].intervals : data.analysable_intervals,duration) : []
  function csv() {
    download(sid+'-tracks.csv',trackCsv(sid,report?.shared_session_id ?? sid,tracks),'text/csv')
  }
  return <section className="video-output-panel scarb-review insight">
    <div className="video-output-heading">
      <div><h3>{summary ? 'Recording summary' : 'Observation coverage'}</h3>
        <p>Run {sid} · Shared session {report?.shared_session_id ?? sid}</p></div>
      {summary && reviews && <button className="video-download-button" onClick={() =>
        download(sid+'-report.json',JSON.stringify({session_id:sid,filename:job.original_filename,
          metrics,tracks,posture_intervals:rows,machine_output:report,saved_reviews:reviews,
          review_counts:report && !report.warning ? counts : null},null,2),'application/json')}>Export report JSON</button>}
    </div>
    {report && !report.warning && <SceneQuality check={report.scene_quality} seek={seek} />}
    {report?.warning && <p role="alert">{report.warning}</p>}
    <div className="insight-grid">
      <div>Processed frames<strong>{frames}</strong></div>
      <div>Landmark records<strong>{metrics?.landmark_records ?? '—'}</strong></div>
      {summary ? <>
        <div>Processing time<strong>{metrics ? time(metrics.elapsed_seconds) : '—'}</strong></div>
        <div>Processing speed<strong>{metrics ? metrics.processing_fps.toFixed(2)+' FPS' : '—'}</strong></div>
      </> : current && <>
        <div>Confirmed frames · {id(current.track_id)}<strong>{current.confirmed} / {frames}</strong></div>
        <div>Unknown posture · confirmed frames<strong>{percent(current.unknown,current.confirmed)}</strong></div>
      </>}
    </div>
    {!report && <p>Posture only. Unknown posture in {postureCounts(rows,undefined).unknown} frames. Regional movement metrics unavailable.</p>}
    {summary && tracks.length > 0 && <>
      <div className="video-output-heading"><h3>Track summaries</h3>
        <button className="video-secondary-button" onClick={csv}>Export tracks CSV</button></div>
      <div className="insight-table"><table><thead><tr>{['Track','Confirmed frames','Analysable','Unavailable','Standard event time','Standard','Standard/min','Experimental'].map(h =>
        <th key={h}>{h}</th>)}</tr></thead><tbody>{tracks.map(t =>
        <tr key={t.track_id}><td>{id(t.track_id)}</td><td>{t.confirmed}</td>
          <td>{t.seconds === undefined ? '—' : time(t.seconds)}</td>
          <td>{t.unavailable_seconds == null ? '—' : time(t.unavailable_seconds)}</td>
          <td>{t.occupied_seconds == null ? '—' : time(t.occupied_seconds)}</td>
          <td>{t.standard ?? '—'}</td>
          <td>{t.rate?.toFixed(2) ?? '—'}</td><td>{t.experimental ?? '—'}</td></tr>)}</tbody></table></div>
      <p>Rates use analysable minutes per track. Overlapping standard events count once for time.
        Experimental suggestions are separate. A dash means unavailable. Zero applies only to analysed time.</p>
      {report && !report.warning && entries.length > 0 && <details>
        <summary>Event times and evidence ({entries.length})</summary>
        <p>Times start at the beginning of this recording. Confirm the track in the video before reviewing a suggestion.</p>
        <div className="insight-table"><table><thead><tr>
          {['Track','Type','Region','Start','End','Duration','Confidence','Evidence'].map(label => <th key={label}>{label}</th>)}
        </tr></thead><tbody>{entries.map(e =>
          <tr key={e.event_id}><td>{id(Number(e.owner))}</td><td>{e.source}</td>
            <td>{e.body_region.replace(/_/g,' ')}</td><td>{e.start_time}</td><td>{e.end_time}</td>
            <td>{time(e.duration_seconds)}</td><td>{e.confidence_label} · Review required</td>
            <td><button type="button" className="video-secondary-button" onClick={() => seek(e.start_seconds)}>Seek</button></td>
          </tr>)}</tbody></table></div>
      </details>}
      {report && !report.warning && <><h3>Saved review status · both types</h3>
        <div className="insight-grid">{counts.map(c => <div key={c.decision}>{c.decision}<strong>{c.count}</strong></div>)}</div>
        <p>Open Event Review to inspect evidence and save decisions. Reopen this report after changes.</p></>}
    </>}
    {!summary && current && <>
      <div className="posture-timeline-toolbar">
        <label>Review track <select value={current.track_id} onChange={e => {setTrack(e.target.value); setRegion('')}}>
          {tracks.map(t => <option key={t.track_id} value={t.track_id}>{id(t.track_id)}</option>)}</select></label>
      </div>
      <p>{current.tentative} tentative · {current.unavailable} track unavailable · {current.review} pose review required.
        Track IDs may change. Check identity visually.</p>
      {!data ? <p>No regional data for this track.</p> : <>
        <h3>{time(data.analysable_seconds)} analysable in any region · {time(data.unavailable_seconds)} unavailable</h3>
        <p>Bars show observed frames as a share of all recording frames. Analysable time requires continuous observations.</p>
        {Object.entries(data.regions).map(([name,r]) => <div className="insight-row" key={name}>
          <span>{name.replace(/_/g,' ')}</span><progress max={frames || 1} value={r.observed_frames} aria-label={name} />
          <span>{r.observed_frames} · {percent(r.observed_frames,frames)} · {time(r.analysable_seconds)}</span></div>)}
        <div className="posture-timeline-toolbar"><label>Unavailable intervals <select value={region} onChange={e => setRegion(e.target.value)}>
          <option value="">No region analysable</option>
          {Object.keys(data.regions).map(n => <option key={n} value={n}>{n.replace(/_/g,' ')}</option>)}</select></label></div>
        <p>Short or interrupted observations can create gaps. A gap alone does not establish occlusion or inactivity.</p>
        <div className="insight-gaps">{breaks.length ? breaks.map(([a,b]) =>
          <button className="video-secondary-button" key={a} onClick={() => seek(a)}>Seek {time(a)} – {time(b)}</button>) : 'No gaps in this selection.'}</div>
      </>}
    </>}
    {!current && report && <p>No track intervals available.</p>}
  </section>
}
