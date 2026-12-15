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

interface PostureTimelineProps {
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
  unknown: 'Unknown posture',
}

function formatTimestamp(seconds: number): string {
  const milliseconds = Math.round(seconds * 1000)
  const minutes = Math.floor(milliseconds / 60000)
  const remainder = (milliseconds % 60000) / 1000

  return `${String(minutes).padStart(2, '0')}:${remainder
    .toFixed(3)
    .padStart(6, '0')}`
}

function formatPosture(status: string): string {
  return POSTURE_LABELS[status] ?? status.replace(/_/g, ' ')
}

function PostureTimeline({
  timelineUrl,
  onSeek,
}: PostureTimelineProps) {
  const [intervals, setIntervals] = useState<PostureInterval[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState('all')

  useEffect(() => {
    const controller = new AbortController()

    getPostureTimeline(timelineUrl, controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return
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
  }, [timelineUrl])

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

  const unknownPercentage =
    totalFrames > 0 ? (unknownFrames / totalFrames) * 100 : 0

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
          Export CSV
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

      {!loading && !error && (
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
              <span>Unknown posture frames</span>
              <strong>{unknownPercentage.toFixed(1)}%</strong>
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
            These are automated, frame-based posture observations.
            Unknown posture does not indicate absence of movement.
            Observations require human verification.
          </div>
        </>
      )}
    </section>
  )
}

export default PostureTimeline
