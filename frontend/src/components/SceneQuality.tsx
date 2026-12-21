export interface SceneCheck {
  method: string
  intervals: {reason:string, start_seconds:number, end_seconds:number, frames:number, excluded:boolean}[]
}
const labels:Record<string,string> = {
  near_black:'Nearly black frame', flat_image:'Very little contrast',
  dim_scene:'Low light suspected', low_detail:'Low detail, possible blur',
  person_not_detected:'Person not detected',
}

export default function SceneQuality({check,seek}:{check?:SceneCheck,seek:(seconds:number)=>void}) {
  if (!check) return <p>Scene quality checks unavailable for this recording.</p>
  const rows = check.intervals
  const excluded = rows.reduce((n,r) => n + (r.excluded ? r.frames : 0),0)
  const review = rows.reduce((n,r) => n + (r.excluded ? 0 : r.frames),0)
  return <details>
    <summary>Scene quality · {excluded} frames excluded from movement analysis · {review} flagged for review</summary>
    <p>Experimental checks cover the whole image. A missing joint may be hidden or outside the frame.
      Verify the cause in the video. Select an interval to inspect it.</p>
    <div style={{maxHeight:220,overflowY:'auto'}}>
      {rows.map(r => <div key={r.start_seconds}>
        <button type="button" className="video-secondary-button" onClick={() => seek(r.start_seconds)}>
          {r.start_seconds.toFixed(2)}–{r.end_seconds.toFixed(2)} s · {labels[r.reason] ?? r.reason} · {r.excluded ? 'Excluded' : 'Review'}
        </button>
      </div>)}
    </div>
  </details>
}
