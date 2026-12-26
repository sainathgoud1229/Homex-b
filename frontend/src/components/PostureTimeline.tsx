import { useEffect, useState } from 'react'
import {
  Activity,
  AlertCircle,
  Download,
  LoaderCircle,
  Play,
} from 'lucide-react'

import {
  getPostureTimeline,
  getResultUrl,
  type PostureInterval,
} from '../services/videoApi'

import MovementReview, { type Report } from './MovementReview'

interface PostureTimelineProps {
  playhead?: number
  movementUrl?: string
  tracked?: boolean
  timelineUrl: string
  onSeek: (seconds: number) => void
}

const POSTURE_LABELS: Record<string, string> = {
  both_hands_raised: 'Both hands raised',
  left_hand_raised: 'Left hand raised',
  right_hand_raised: 'Right hand raised',
  both_hands_lowered: 'Both hands lowered',
  neither_hand_raised: 'Neither hand raised',
  left_raised_right_unknown: 'Left raised · Right unknown',
  right_raised_left_unknown: 'Right raised · Left unknown',
  left_lowered_right_unknown: 'Left lowered · Right unknown',
  right_lowered_left_unknown: 'Right lowered · Left unknown',
  left_shoulder_level_right_unknown: 'Left at shoulder level · Right unknown',
  right_shoulder_level_left_unknown: 'Right at shoulder level · Left unknown',
  track_unavailable: 'Track unavailable',
  track_tentative: 'Tentative track',
  pose_requires_review: 'Pose requires review',
  unknown: 'Unknown posture',
}

function formatTimestamp(seconds: number): string {
  const milliseconds = Math.round(seconds * 1000)
  const parts = [Math.floor(milliseconds / 3600000), Math.floor(milliseconds / 60000) % 60,
    Math.floor(milliseconds / 1000) % 60]
  return parts.map(v => String(v).padStart(2, '0')).join(':') + '.' + String(milliseconds % 1000).padStart(3, '0')
}

function formatPosture(status: string): string {
  return POSTURE_LABELS[status] ?? status.replace(/_/g, ' ')
}

function PostureTimeline({
  playhead,
  tracked = false,
  movementUrl,
  timelineUrl,
  onSeek,
}: PostureTimelineProps) {
  const [report, setReport] = useState<Report | null>(null)
  const [reportError, setReportError] = useState('')
  useEffect(() => {
    if (!movementUrl) return
    const controller = new AbortController()
    fetch(getResultUrl(movementUrl), { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error('Movement report unavailable')
        return response.json() as Promise<Report>
      })
      .then(data => { if (!controller.signal.aborted) setReport(data) })
      .catch(() => { if (!controller.signal.aborted) setReportError('Movement report unavailable. Check the local server.') })
    return () => controller.abort()
  }, [movementUrl])
  const [track, setTrack] = useState('')
  const [allIntervals, setIntervals] = useState<PostureInterval[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState('all')

  useEffect(() => {
    const controller = new AbortController()

    getPostureTimeline(timelineUrl, controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return
        if (data.some((row) => (row.track_id !== undefined) !== tracked)) {
          throw new Error('Timeline does not match the tracking mode.')
        }
        setIntervals(data)
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return

        setError(
          err instanceof Error
            ? err.message
            : 'Unable to load posture timeline.',
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })

    return () => controller.abort()
  }, [timelineUrl, tracked])

  const tracks = new Set<number>()
  for (const row of allIntervals) {
    if (row.track_id !== undefined) tracks.add(row.track_id)
  }
  const intervals = tracked
    ? allIntervals.filter((row) => row.track_id === Number(track))
    : allIntervals
  const excluded = new Set(['track_tentative', 'track_unavailable', 'pose_requires_review'])
  const confirmedFrames = intervals.reduce(
    (count, row) => count + (excluded.has(row.hand_raise_status) ? 0 : row.frame_count), 0,
  )

  const statuses = Array.from(
    new Set(intervals.map((interval) => interval.hand_raise_status)),
  ).sort()

  const filteredIntervals =
    filter === 'all'
      ? intervals
      : intervals.filter(
          (interval) => interval.hand_raise_status === filter,
        )

  const totalFrames = intervals.reduce(
    (total, interval) => total + interval.frame_count,
    0,
  )

  const unknownFrames = intervals
    .filter((interval) => interval.hand_raise_status === 'unknown')
    .reduce((total, interval) => total + interval.frame_count, 0)

  const singleArmFrames = intervals
    .filter((interval) => interval.hand_raise_status.endsWith('_unknown'))
    .reduce((total, interval) => total + interval.frame_count, 0)

  const unknownPercentage =
    confirmedFrames > 0 ? (unknownFrames / confirmedFrames) * 100 : 0

  return (
    <section className="video-output-panel">
      <div className="video-output-heading">
        <div>
          <h3>
            <Activity size={18} /> Posture observation timeline
          </h3>
          <p>Select an interval to seek to its starting timestamp.</p>
        </div>

        <a
          href={getResultUrl(timelineUrl)}
          download
          className="video-download-button"
        >
          <Download size={15} />
          {tracked ? 'Export all tracks CSV' : 'Export CSV'}
        </a>
      </div>

      {loading && (
        <div className="video-processing-panel">
          <LoaderCircle className="video-spin" size={20} />
          Loading posture observations...
        </div>
      )}

      {error && (
        <div className="video-error-panel" role="alert">
          <AlertCircle size={18} />
          <p>{error}</p>
        </div>
      )}

      {!loading && !error && tracked && (
        <div className="posture-timeline-toolbar">
          {tracks.size === 0 ? (
            <p>No track IDs assigned in this recording.</p>
          ) : (
            <>
              <label htmlFor="review-track">Review track</label>
              <select
                id="review-track"
                value={track}
                onChange={(event) => {
                  setTrack(event.target.value)
                  setFilter('all')
                }}
              >
                <option value="">Select a track</option>
                {Array.from(tracks).sort((a, b) => a - b).map((id) => (
                  <option key={id} value={id}>ID {String(id).padStart(3, '0')}</option>
                ))}
              </select>
              {track && <span>Confirmed track frames · {confirmedFrames} / {totalFrames}</span>}
            </>
          )}
        </div>
      )}

      {reportError && <p role="alert">{reportError}</p>}
      {report && <MovementReview playhead={playhead} report={report} track={track} seek={onSeek} />}
      {!loading && !error && (!tracked || track !== '') && (
        <>
          <div className="video-metrics-grid">
            <article>
              <span>Posture intervals</span>
              <strong>{intervals.length}</strong>
            </article>

            <article>
              <span>Processed frames</span>
              <strong>{totalFrames}</strong>
            </article>

            <article>
              <span>{tracked ? 'Unknown posture · confirmed frames' : 'Unknown posture frames'}</span>
              <strong>{confirmedFrames ? `${unknownPercentage.toFixed(1)}%` : '—'}</strong>
            </article>

            <article>
              <span>Frames reporting one arm</span>
              <strong>{singleArmFrames}</strong>
            </article>
          </div>

          <div className="posture-timeline-toolbar">
            <label htmlFor="posture-filter">
              Filter posture
            </label>

            <select
              id="posture-filter"
              value={filter}
              onChange={(event) => setFilter(event.target.value)}
            >
              <option value="all">All observations</option>

              {statuses.map((status) => (
                <option key={status} value={status}>
                  {formatPosture(status)}
                </option>
              ))}
            </select>

            <span>
              Showing {filteredIntervals.length} of {intervals.length}
            </span>
          </div>

          {filteredIntervals.length === 0 ? (
            <p>No posture intervals available.</p>
          ) : (
            <div className="posture-table-container">
              <table className="posture-timeline-table">
                <thead>
                  <tr>
                    <th>Start</th>
                    <th>End</th>
                    <th>Duration</th>
                    <th>Posture observation</th>
                    <th>Frames</th>
                    <th>Playback</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredIntervals.map((interval) => (
                    <tr
                      key={`${interval.session_id}-${interval.start_frame}`}
                    >
                      <td>{formatTimestamp(interval.start_seconds)}</td>

                      <td>{formatTimestamp(interval.end_seconds)}</td>

                      <td>{interval.duration_seconds.toFixed(3)} s</td>

                      <td>
                        <span
                          className={`posture-status posture-${
                            interval.hand_raise_status
                          }`}
                        >
                          {formatPosture(interval.hand_raise_status)}
                        </span>
                      </td>

                      <td>{interval.frame_count}</td>

                      <td>
                        <button
                          type="button"
                          className="video-secondary-button"
                          onClick={() => onSeek(interval.start_seconds)}
                          aria-label={`Seek to ${formatTimestamp(
                            interval.start_seconds,
                          )}`}
                        >
                          <Play size={14} />
                          Seek
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="video-upload-note">
            <AlertCircle size={14} />
            {tracked
              ? 'The video shows all tracks. The table follows only the selected ID. IDs may switch or fragment.'
              : 'The person shown can change between frames.'}{' '}
            Partial labels describe only the observed arm.
            Unknown posture does not indicate absence of movement.
            Observations require human verification.
          </div>
        </>
      )}
    </section>
  )
}

export default PostureTimeline
