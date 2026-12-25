type Frame = {
  capture: number
  sent: number
  received: number
  pipeline?: number
  poses: number
}

function latency(values: number[]) {
  const sorted = values.filter(v => Number.isFinite(v) && v >= 0).sort((a,b) => a-b)
  if (!sorted.length) return null
  const rank = (q: number) => Number(sorted[Math.ceil(sorted.length*q)-1].toFixed(2))
  return { samples: sorted.length, median: rank(.5), p95: rank(.95) }
}

export function liveTiming(rows: Frame[], sends: number, hasReport: boolean, closeCode: number) {
  const elapsed = rows.length ? rows[rows.length-1].received - rows[0].capture : 0
  const gaps = rows.slice(1).map((r,i) => r.received - rows[i].received)
  return {
    version: 1, transport: 'websocket', report_received: hasReport, close_code: closeCode,
    sent: sends, paired: rows.length, unpaired: sends - rows.length,
    active_ms: Number(elapsed.toFixed(2)),
    fps: elapsed > 0 ? Number((1000*rows.length/elapsed).toFixed(2)) : null,
    capture_to_jpeg_ms: latency(rows.map(r => r.received-r.capture)),
    send_to_jpeg_ms: latency(rows.map(r => r.received-r.sent)),
    pipeline_ms: latency(rows.map(r => r.pipeline ?? NaN)),
    gaps_over_500ms: gaps.filter(v => v>500).length,
    longest_interval_ms: gaps.length ? Number(Math.max(...gaps).toFixed(2)) : null,
    no_pose_frames: rows.filter(r => r.poses===0).length,
    multi_pose_frames: rows.filter(r => r.poses>1).length,
  }
}
export type TimingFrame = Frame
