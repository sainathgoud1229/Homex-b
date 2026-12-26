import { liveTiming, type TimingFrame } from './liveTiming'
import { SharedSession } from './SharedSession'
import { validCode } from './sharedCode'
import { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  Camera,
  CheckCircle2,
  CircleStop,
  Clock3,
  LoaderCircle,
  ShieldCheck,
  Video,
  Wifi,
  WifiOff,
} from 'lucide-react'

import MovementReview, { type Report } from './MovementReview'
import './VideoAnalysis.css'
import './LiveMonitoring.css'

const WS_URL = 'ws://127.0.0.1:8000/api/v1/live/ws?movement=1'

interface CameraDevice {
  deviceId: string
  label: string
}

interface PoseSummary {
  person_detected: boolean
  poses: number
  detections: number
  candidate_count: number | null
  slow_count?: number
  paired_elbows?: boolean
}

interface LiveResult {
  pipeline_ms?: number
  frame_index: number
  timestamp: string
  timestamp_seconds: number
  summary: PoseSummary
}

type ConnectionStatus =
  | 'idle'
  | 'connecting'
  | 'connected'
  | 'finishing'
  | 'stopped'
  | 'error'

function LiveMonitoring() {
  const videoRef = useRef<HTMLVideoElement>(null)
  const captureCanvasRef = useRef<HTMLCanvasElement>(null)
  const socketRef = useRef<WebSocket | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const previewUrlRef = useRef<string | null>(null)
  const stoppedRef = useRef(false)

  const [timing, setTiming] = useState<ReturnType<typeof liveTiming> | null>(null)
  const [devices, setDevices] = useState<CameraDevice[]>([])
  const [selectedDevice, setSelectedDevice] = useState('')
  const [sharedCode, setSharedCode] = useState('')
  const [consent, setConsent] = useState(false)
  const [status, setStatus] = useState<ConnectionStatus>('idle')
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [timestamp, setTimestamp] = useState('--:--:--.---')
  const [frameIndex, setFrameIndex] = useState(0)
  const [summary, setSummary] = useState<PoseSummary | null>(null)
  const [report, setReport] = useState<Report | null>(null)
  const [track, setTrack] = useState('')
  const [position, setPosition] = useState(0)
  const evidence = useRef<{ time: number; url: string }[]>([])
  const bytes = useRef(0)
  const player = useRef<number | null>(null)
  const [playing, setPlaying] = useState(false)

  function pauseReview() {
    if (player.current !== null) window.clearTimeout(player.current)
    setPlaying(false)
  }

  function showFrame(index: number) {
    const item = evidence.current[index]
    if (!item) return
    setPosition(index)
    setPreviewUrl(item.url)
    setTimestamp(item.time.toFixed(3) + ' s')
    setFrameIndex(index)
  }

  function reviewFrom(index: number) {
    pauseReview()
    const frames = evidence.current
    if (!frames.length) return
    document.getElementById('live-evidence')?.scrollIntoView({ block: 'center' })
    setPlaying(true)
    const step = (i: number) => {
      showFrame(i)
      if (!frames[i+1]) { setPlaying(false); return }
      player.current = window.setTimeout(() => step(i+1), 1000*(frames[i+1].time-frames[i].time))
    }
    step(index)
  }
  const [error, setError] = useState<string | null>(null)

  const isActive = status === 'connecting' || status === 'connected' || status === 'finishing'

  useEffect(() => {
    let active = true
    let request = 0
    async function loadCameras() {
      const current = ++request
      try {
        if (!navigator.mediaDevices?.enumerateDevices) return
        const available = await navigator.mediaDevices.enumerateDevices()
        if (!active || current !== request) return
        const cameras = available.filter(d => d.kind === 'videoinput').map((d, index) => ({
          deviceId: d.deviceId, label: d.label || `Camera ${index + 1}`,
        }))
        setDevices(cameras)
        setSelectedDevice(old => cameras.some(d => d.deviceId === old) ? old : cameras[0]?.deviceId ?? '')
      } catch {
        if (active && current === request) setError('Unable to list cameras. Try the default camera.')
      }
    }
    void loadCameras()
    navigator.mediaDevices?.addEventListener('devicechange', loadCameras)
    return () => {
      active = false
      navigator.mediaDevices?.removeEventListener('devicechange', loadCameras)
      if (player.current !== null) window.clearTimeout(player.current)
      evidence.current.forEach(item => URL.revokeObjectURL(item.url))
      stoppedRef.current = true
      socketRef.current?.close()
      streamRef.current?.getTracks().forEach((track) => track.stop())

      if (previewUrlRef.current) {
        URL.revokeObjectURL(previewUrlRef.current)
      }
    }
  }, [])

  const stopMonitoring = () => {
    stoppedRef.current = true

    const socket = socketRef.current
    if (socket?.readyState === WebSocket.OPEN && status === 'connected') {
      setStatus('finishing')
      socket.send(new ArrayBuffer(0))
    } else {
      socketRef.current = null
      socket?.close()
      setStatus('stopped')
    }

    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null

    if (videoRef.current) {
      videoRef.current.srcObject = null
    }

    setError(null)
  }

  const startMonitoring = async () => {
    if (!consent) {
      setError('Please confirm consent before starting camera monitoring.')
      return
    }

    if (isActive) return

    setError(null)
    setTiming(null)
    setSessionId(null)
    setPreviewUrl(null)
    previewUrlRef.current = null
    setTimestamp('--:--:--.---')
    setFrameIndex(0)
    setSummary(null)
    pauseReview()
    evidence.current.forEach(item => URL.revokeObjectURL(item.url))
    evidence.current = []
    bytes.current = 0
    setReport(null)
    setTrack('')
    setPosition(0)
    setStatus('connecting')
    stoppedRef.current = false

    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error(
          'Camera access is unavailable. Use localhost or HTTPS in a supported browser.',
        )
      }

      const constraints: MediaStreamConstraints = {
        audio: false,
        video: {
          ...(selectedDevice
            ? { deviceId: { exact: selectedDevice } }
            : {}),
          width: { ideal: 640 },
          height: { ideal: 480 },
          frameRate: { ideal: 10, max: 15 },
        },
      }

      const stream = await navigator.mediaDevices.getUserMedia(
        constraints,
      )

      if (stoppedRef.current) {
        stream.getTracks().forEach((track) => track.stop())
        return
      }

      streamRef.current = stream

      const video = videoRef.current

      if (!video) {
        throw new Error('Camera preview element is unavailable.')
      }

      video.srcObject = stream
      await video.play()
      if (stoppedRef.current || streamRef.current !== stream) {
        stream.getTracks().forEach(track => track.stop())
        return
      }

      const socket = new WebSocket(WS_URL + (sharedCode ? '&shared_session_id=' + encodeURIComponent(sharedCode) : ''))
      socket.binaryType = 'blob'
      socketRef.current = socket

      const timings: TimingFrame[] = []
      let capture = 0
      let sent = 0
      let sends = 0
      let pending: LiveResult | null = null
      let waitingForImage = false
      let frameTime = 0
      let receivedReport = false
      let lastPresented = -1

      let encodeFailures = 0
      const sendNextFrame = () => {
        if (
          stoppedRef.current ||
          socket.readyState !== WebSocket.OPEN ||
          waitingForImage
        ) {
          return
        }

        const currentVideo = videoRef.current
        const canvas = captureCanvasRef.current

        if (
          !currentVideo ||
          !canvas ||
          currentVideo.readyState < HTMLMediaElement.HAVE_CURRENT_DATA
        ) {
          window.setTimeout(sendNextFrame, 200)
          return
        }

        const presented = currentVideo.getVideoPlaybackQuality?.().totalVideoFrames ?? 0
        if (presented > 0 && presented === lastPresented) {
          window.setTimeout(sendNextFrame, 15)
          return
        }
        lastPresented = presented
        const context = canvas.getContext('2d')

        if (!context) {
          socket.close()
          setError('Could not initialize the camera capture canvas.')
          return
        }

        const width = Math.min(960, currentVideo.videoWidth)
        const height = currentVideo.videoWidth
          ? Math.round(currentVideo.videoHeight * width / currentVideo.videoWidth) : 0

        if (!width || !height) {
          window.setTimeout(sendNextFrame, 200)
          return
        }

        canvas.width = width
        canvas.height = height

        capture = performance.now()
        context.drawImage(currentVideo, 0, 0, width, height)

        waitingForImage = true

        canvas.toBlob(
          (blob) => {
            if (stoppedRef.current || socket.readyState !== WebSocket.OPEN) return
            if (!blob || !blob.size || blob.size > 2 * 1024 * 1024) {
              waitingForImage = false
              if (++encodeFailures <= 3) {
                window.setTimeout(sendNextFrame, 100)
              } else {
                stoppedRef.current = true
                stream.getTracks().forEach(track => track.stop())
                setStatus('finishing')
                setError('Camera encoding failed repeatedly. Review captured frames or restart.')
                socket.send(new ArrayBuffer(0))
              }
              return
            }
            encodeFailures = 0

            sent = performance.now()
            socket.send(blob)
            sends++
          },
          'image/jpeg',
          0.75,
        )
      }

      const limit = window.setTimeout(() => {
        if (socketRef.current === socket && !stoppedRef.current) {
          stoppedRef.current = true
          stream.getTracks().forEach(item => item.stop())
          if (socket.readyState === WebSocket.OPEN) {
            setStatus('finishing')
            socket.send(new ArrayBuffer(0))
          } else socket.close()
        }
      }, 90000)
      socket.onopen = () => {
        if (!stoppedRef.current) {
          setStatus('connecting')
        }
      }

      socket.onmessage = (event: MessageEvent) => {
        if (socketRef.current !== socket) return

        if (typeof event.data === 'string') {
          let message: Record<string, unknown>

          try {
            message = JSON.parse(event.data) as Record<string, unknown>
          } catch {
            setError('Received an invalid message from the live API.')
            return
          }

          if (message.type === 'movement') {
            receivedReport = true
            setReport(message.report as Report)
            setPosition(Math.max(0, evidence.current.length - 1))
            return
          }

          if (message.type === 'connected') {
            if (stoppedRef.current) return
            setSessionId(String(message.session_id))
            setStatus('connected')
            sendNextFrame()
            return
          }

          if (message.type === 'result') {
            const result = message as unknown as LiveResult

            pending = result
            setTimestamp(result.timestamp)
            setFrameIndex(result.frame_index)
            setSummary(result.summary)
            frameTime = result.timestamp_seconds
            return
          }

          if (message.type === 'error') {
            setError(
              typeof message.message === 'string'
                ? message.message
                : 'The live processing API returned an error.',
            )
          }

          return
        }

        // The backend sends a binary annotated JPEG after each JSON result.
        if (event.data instanceof Blob) {
          if (pending && waitingForImage) {
            timings.push({ capture, sent, received: performance.now(),
              pipeline: pending.pipeline_ms, poses: pending.summary.poses })
          }
          pending = null
          const newUrl = URL.createObjectURL(event.data)

          evidence.current.push({ time: frameTime, url: newUrl })
          bytes.current += event.data.size
          previewUrlRef.current = newUrl
          setPreviewUrl(newUrl)
          waitingForImage = false
          if (!stoppedRef.current && (bytes.current >= 64*1024*1024 || frameTime >= 89.5)) {
            stoppedRef.current = true
            stream.getTracks().forEach(item => item.stop())
            setStatus('finishing')
            socket.send(new ArrayBuffer(0))
          } else if (!stoppedRef.current) {
            window.setTimeout(sendNextFrame, 12)
          }
        }
      }

      socket.onerror = () => {
        if (!stoppedRef.current) {
          setError('WebSocket connection failed. Check that the backend is running.')
          setStatus('error')
        }
      }

      socket.onclose = (event) => {
        window.clearTimeout(limit)
        if (socketRef.current === socket) {
          socketRef.current = null
          setTiming(liveTiming(timings, sends, receivedReport, event.code))
          if (!receivedReport) setError('Live session ended without a report. Check the backend terminal.')
          setStatus('stopped')
          stoppedRef.current = true
          streamRef.current?.getTracks().forEach((track) => track.stop())
          streamRef.current = null

          if (videoRef.current) {
            videoRef.current.srcObject = null
          }
        }
      }
    } catch (err) {
      streamRef.current?.getTracks().forEach((track) => track.stop())
      streamRef.current = null

      if (videoRef.current) {
        videoRef.current.srcObject = null
      }

      setStatus('error')
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to start live monitoring.',
      )
    }
  }

  const getStatusLabel = () => {
    if (status === 'connected') return 'Live processing'
    if (status === 'connecting') return 'Connecting'
    if (status === 'error') return 'Connection error'
    if (status === 'finishing') return 'Preparing review'
    if (status === 'stopped') return 'Stopped'
    return 'Ready'
  }

  return (
    <div className="live-monitoring-page">
      <div className="live-page-heading">
        <div>
          <div className="eyebrow">REAL-TIME OBSERVATION WORKSPACE</div>
          <h1>Live Monitoring</h1>
          <p>
            Local camera-based body pose observation and frame-level
            observability.
          </p>
        </div>

        <div className={`live-connection-badge ${status}`}>
          {status === 'connected' ? (
            <Wifi size={14} />
          ) : status === 'connecting' ? (
            <LoaderCircle className="live-spin" size={14} />
          ) : (
            <WifiOff size={14} />
          )}
          {getStatusLabel()}
        </div>
      </div>

      <section className="live-consent-panel">
        <div className="live-consent-icon">
          <ShieldCheck size={21} />
        </div>

        <div className="live-consent-content">
          <strong>Consent and privacy confirmation</strong>
          <p>
            Confirm that the required parent/guardian or authorized
            participant consent has been obtained before camera capture.
            Annotated frames stay in this tab for review for up to 90 seconds of capture or 64 MB.
            Replay clears when you leave. Event IDs, times and body regions are stored locally. Save notes before leaving.
          </p>

          <label className="live-consent-checkbox">
            <input
              type="checkbox"
              checked={consent}
              onChange={(event) => setConsent(event.target.checked)}
              disabled={isActive}
            />
            <span>
              I confirm that the required consent and authorization
              are in place.
            </span>
          </label>
        </div>
      </section>

      <section className="live-control-panel">
        <div className="live-control-heading">
          <div>
            <h2>Session controls</h2>
            <p>Configure your camera and observation session.</p>
          </div>

          <span className="live-local-label">
            <span />
            Local processing
          </span>
        </div>

        <SharedSession value={sharedCode} change={setSharedCode} disabled={isActive} />
        <div className="live-control-row">
          <label className="live-camera-select">
            <span>Camera device</span>
            <select
              value={selectedDevice}
              onChange={(event) => setSelectedDevice(event.target.value)}
              disabled={isActive}
            >
              {devices.length === 0 && (
                <option value="">Default camera</option>
              )}

              {devices.map((device) => (
                <option key={device.deviceId} value={device.deviceId}>
                  {device.label}
                </option>
              ))}
            </select>
          </label>

          <div className="live-action-buttons">
            <button
              className="live-start-button"
              onClick={startMonitoring}
              disabled={!validCode(sharedCode) || !consent || isActive}
            >
              <Camera size={16} />
              Start monitoring
            </button>

            <button
              className="live-stop-button"
              onClick={stopMonitoring}
              disabled={!isActive || status === 'finishing'}
            >
              <CircleStop size={16} />
              Stop
            </button>
          </div>
        </div>

        <div className="live-session-reference">
          <span>Observation Session ID</span>
          <code>{sessionId || 'Session not started'}</code>
          <span className="live-timestamp">
            <Clock3 size={13} />
            {timestamp}
          </span>
        </div>
      </section>

      {error && (
        <div className="live-error-message" role="alert">
          <AlertCircle size={17} />
          <span>{error}</span>
        </div>
      )}

      <div className="live-workspace-grid">
        <section className="live-preview-panel">
          <div className="live-panel-heading">
            <div>
              <h2>Live pose preview</h2>
              <p>Backend-annotated camera frames</p>
            </div>

            <span className={`live-preview-status ${status}`}>
              <span />
              {status === 'connected' ? 'LIVE' : 'PREVIEW'}
            </span>
          </div>

          <div className="live-preview-stage">
            {previewUrl ? (
              <img
                src={previewUrl}
                alt="Live camera frame with pose annotations"
              />
            ) : (
              <div className="live-preview-placeholder">
                <div className="live-placeholder-icon">
                  <Video size={34} />
                </div>
                <strong>Camera preview is waiting</strong>
                <span>
                  Confirm consent and start monitoring to view
                  annotated frames.
                </span>
              </div>
            )}
          </div>

          <div id="live-evidence" className="live-preview-footer">
            {report && !isActive && report.frames > 0 && <>
              <button type="button" className="video-secondary-button" onClick={() => playing ? pauseReview() : reviewFrom(position >= report.frames-1 ? 0 : position)}>
                {playing ? 'Pause' : 'Replay'}
              </button>
              <input type="range" aria-label="Review frame" min={0} max={report.frames-1} value={position}
                onChange={e => { pauseReview(); showFrame(Number(e.target.value)) }} />
            </>}
            <span>Frame index: {frameIndex}</span>
            <span>Resolution: backend resized to maximum 960 px width</span>
          </div>
        </section>

        <section className="live-summary-panel">
          <div className="live-panel-heading">
            <div>
              <h2>Session summary</h2>
              <p>Current frame-level observations</p>
            </div>
            <ActivityIcon />
          </div>

          <div className="live-metric-card">
            <span>Person detection</span>
            <strong>
              {summary
                ? summary.person_detected
                  ? 'Detected'
                  : 'Not detected'
                : 'Waiting'}
            </strong>
            <small>
              {summary
                ? 'Current processed frame'
                : 'No processed frame available'}
            </small>
          </div>

          <div className="live-metric-card">
            <span>Poses / detections in last captured frame</span>
            <strong>{summary ? summary.poses + ' / ' + summary.detections : '—'}</strong>
          </div>
          <div className="live-repetition-notice" role="status">
            <strong>Repeated movement candidates</strong>
            <span>{report
              ? report.tracks.some(t => t.analysable_seconds > 0)
                ? report.tracks.reduce((n, t) => n+t.events.length, 0) + ' candidates in analysable intervals'
                : 'Insufficient continuous observation'
              : summary?.candidate_count != null
                ? summary.candidate_count + ' provisional · updated every 3 seconds'
                : 'Awaiting continuous observation'}</span>
            <span>Experimental slow elbow reviews · {(report
              ? report.tracks.reduce((n, t) => n + (t.slow_elbow_reviews?.length ?? 0), 0)
              : summary?.slow_count) || '—'}</span>
            {isActive && <span>{summary?.paired_elbows
              ? 'Both elbows tracked in this frame.'
              : 'Step back so both shoulders and elbows stay in view.'}</span>}
            <span>Counts are provisional until Stop. Review each track before exporting.</span>
          </div>

          <div className="live-observation-note">
            <CheckCircle2 size={15} />
            <span>
              Frame-level pose observations are not clinical assessments.
            </span>
          </div>
        </section>
      </div>

      {timing && !isActive && <section className="video-output-panel">
        <h3>Live session performance</h3>
        <p>{timing.report_received ? 'Report received' : 'Incomplete session'} · {timing.paired} paired frames · {timing.fps ?? '—'} FPS · {timing.unpaired} unanswered</p>
        <p>Capture to JPEG p95 {timing.capture_to_jpeg_ms?.p95 ?? '—'} ms · Pipeline p95 {timing.pipeline_ms?.p95 ?? '—'} ms · Gaps over 500 ms {timing.gaps_over_500ms}</p>
        <button type="button" className="video-secondary-button" onClick={() => {
          const url = URL.createObjectURL(new Blob([JSON.stringify(timing, null, 2)], { type: 'application/json' }))
          const link = document.createElement('a')
          link.href = url
          link.download = 'live-timing-' + Date.now() + '.json'
          link.click()
          window.setTimeout(() => URL.revokeObjectURL(url), 1000)
        }}>Download timing JSON</button>
      </section>}

      {report && !isActive && <section className="video-output-panel">
        <div className="posture-timeline-toolbar">
          <label htmlFor="live-review-track">Review track</label>
          <select id="live-review-track" value={track} onChange={e => setTrack(e.target.value)}>
            <option value="">Select a track</option>
            {report.tracks.map(row => <option key={row.track_id} value={row.track_id}>ID {String(row.track_id).padStart(3, '0')} · {row.analysable_seconds > 0 ? row.events.length : '—'} standard · {row.slow_elbow_reviews?.length || '—'} slow</option>)}
          </select>
        </div>
        <MovementReview key={report.session_id} report={report} track={track} seek={seconds => {
          const i = evidence.current.findIndex(frame => frame.time >= seconds)
          reviewFrom(Math.max(0, i < 0 ? evidence.current.length-1 : i-1))
        }} />
      </section>}

      <video
        ref={videoRef}
        className="live-capture-video"
        muted
        playsInline
      />

      <canvas ref={captureCanvasRef} className="live-capture-canvas" />
    </div>
  )
}

function ActivityIcon() {
  return <Camera size={19} className="live-heading-icon" />
}

export default LiveMonitoring
