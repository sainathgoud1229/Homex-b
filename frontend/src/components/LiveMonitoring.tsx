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

import './LiveMonitoring.css'

const WS_URL = 'ws://localhost:8000/api/v1/live/ws'

interface CameraDevice {
  deviceId: string
  label: string
}

interface Landmark {
  index: number
  name: string
  x: number
  y: number
  z: number
  visibility: number
  presence: number
  inside_frame: boolean
  observable: boolean
}

interface PoseSummary {
  person_detected: boolean
  pose_confidence: number | null
  landmarks_detected: number
}

interface LiveResult {
  type: 'result'
  session_id: string
  frame_index: number
  timestamp: string
  timestamp_seconds: number
  summary: PoseSummary
  landmarks: Landmark[]
}

type ConnectionStatus =
  | 'idle'
  | 'connecting'
  | 'connected'
  | 'stopped'
  | 'error'

function LiveMonitoring() {
  const videoRef = useRef<HTMLVideoElement>(null)
  const captureCanvasRef = useRef<HTMLCanvasElement>(null)
  const socketRef = useRef<WebSocket | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const previewUrlRef = useRef<string | null>(null)
  const stoppedRef = useRef(false)

  const [devices, setDevices] = useState<CameraDevice[]>([])
  const [selectedDevice, setSelectedDevice] = useState('')
  const [consent, setConsent] = useState(false)
  const [status, setStatus] = useState<ConnectionStatus>('idle')
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [timestamp, setTimestamp] = useState('--:--:--.---')
  const [frameIndex, setFrameIndex] = useState(0)
  const [summary, setSummary] = useState<PoseSummary | null>(null)
  const [landmarks, setLandmarks] = useState<Landmark[]>([])
  const [error, setError] = useState<string | null>(null)

  const isActive = status === 'connecting' || status === 'connected'

  const loadCameras = async () => {
    try {
      const available = await navigator.mediaDevices.enumerateDevices()

      const cameras = available
        .filter((device) => device.kind === 'videoinput')
        .map((device, index) => ({
          deviceId: device.deviceId,
          label: device.label || `Camera ${index + 1}`,
        }))

      setDevices(cameras)

      if (!selectedDevice && cameras.length > 0) {
        setSelectedDevice(cameras[0].deviceId)
      }
    } catch {
      setError('Unable to list camera devices in this browser.')
    }
  }

  useEffect(() => {
    void loadCameras()

    navigator.mediaDevices?.addEventListener(
      'devicechange',
      loadCameras,
    )

    return () => {
      navigator.mediaDevices?.removeEventListener(
        'devicechange',
        loadCameras,
      )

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
    socketRef.current = null

    if (socket && socket.readyState < WebSocket.CLOSING) {
      socket.close(1000, 'Monitoring stopped by user')
    }

    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null

    if (videoRef.current) {
      videoRef.current.srcObject = null
    }

    setStatus('stopped')
    setError(null)
  }

  const startMonitoring = async () => {
    if (!consent) {
      setError('Please confirm consent before starting camera monitoring.')
      return
    }

    if (isActive) return

    setError(null)
    setSessionId(null)
    setPreviewUrl(null)
    setTimestamp('--:--:--.---')
    setFrameIndex(0)
    setSummary(null)
    setLandmarks([])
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

      const socket = new WebSocket(WS_URL)
      socket.binaryType = 'blob'
      socketRef.current = socket

      let waitingForImage = false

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

        const context = canvas.getContext('2d')

        if (!context) {
          setError('Could not initialize the camera capture canvas.')
          return
        }

        const width = currentVideo.videoWidth
        const height = currentVideo.videoHeight

        if (!width || !height) {
          window.setTimeout(sendNextFrame, 200)
          return
        }

        canvas.width = width
        canvas.height = height

        context.drawImage(currentVideo, 0, 0, width, height)

        waitingForImage = true

        canvas.toBlob(
          (blob) => {
            if (
              !blob ||
              stoppedRef.current ||
              socket.readyState !== WebSocket.OPEN
            ) {
              waitingForImage = false
              return
            }

            if (blob.size > 2 * 1024 * 1024) {
              waitingForImage = false
              setError('Captured frame exceeds the backend 2 MB limit.')
              return
            }

            socket.send(blob)
          },
          'image/jpeg',
          0.75,
        )
      }

      socket.onopen = () => {
        if (!stoppedRef.current) {
          setStatus('connecting')
        }
      }

      socket.onmessage = (event: MessageEvent) => {
        if (stoppedRef.current) return

        if (typeof event.data === 'string') {
          let message: Record<string, unknown>

          try {
            message = JSON.parse(event.data) as Record<string, unknown>
          } catch {
            setError('Received an invalid message from the live API.')
            return
          }

          if (message.type === 'connected') {
            setSessionId(String(message.session_id))
            setStatus('connected')
            sendNextFrame()
            return
          }

          if (message.type === 'result') {
            const result = message as unknown as LiveResult

            setTimestamp(result.timestamp)
            setFrameIndex(result.frame_index)
            setSummary(result.summary)
            setLandmarks(result.landmarks || [])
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
          const newUrl = URL.createObjectURL(event.data)

          if (previewUrlRef.current) {
            URL.revokeObjectURL(previewUrlRef.current)
          }

          previewUrlRef.current = newUrl
          setPreviewUrl(newUrl)

          waitingForImage = false

          // Small delay limits processing load on the local laptop.
          window.setTimeout(sendNextFrame, 150)
        }
      }

      socket.onerror = () => {
        if (!stoppedRef.current) {
          setError('WebSocket connection failed. Check that the backend is running.')
          setStatus('error')
        }
      }

      socket.onclose = () => {
        if (!stoppedRef.current) {
          setStatus('stopped')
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

  const observableCount = landmarks.filter(
    (landmark) => landmark.observable,
  ).length

  const getStatusLabel = () => {
    if (status === 'connected') return 'Live processing'
    if (status === 'connecting') return 'Connecting'
    if (status === 'error') return 'Connection error'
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
            Frames are processed by the local backend.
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

        <div className="live-control-row">
          <label className="live-camera-select">
            <span>Camera device</span>
            <select
              value={selectedDevice}
              onChange={(event) => setSelectedDevice(event.target.value)}
              disabled={isActive}
            >
              {devices.length === 0 && (
                <option value="">No camera detected</option>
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
              disabled={!consent || isActive || devices.length === 0}
            >
              <Camera size={16} />
              Start monitoring
            </button>

            <button
              className="live-stop-button"
              onClick={stopMonitoring}
              disabled={!isActive}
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

          <div className="live-preview-footer">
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
            <span>Pose confidence</span>
            <strong>
              {summary?.pose_confidence != null
                ? `${(summary.pose_confidence * 100).toFixed(1)}%`
                : 'Unavailable'}
            </strong>
            <small>Model output for the current frame</small>
          </div>

          <div className="live-metric-card">
            <span>Observable landmarks</span>
            <strong>
              {summary ? `${observableCount} / ${landmarks.length}` : '—'}
            </strong>
            <small>
              {summary
                ? `${summary.landmarks_detected} landmarks detected`
                : 'Waiting for pose observations'}
            </small>
          </div>

          <div className="live-repetition-notice">
            <strong>Repeated movement analysis</strong>
            <span>
              Temporal repetition detection is not yet connected to this
              live workspace. No repetition events are being claimed.
            </span>
          </div>

          <div className="live-observation-note">
            <CheckCircle2 size={15} />
            <span>
              Frame-level pose observations are not clinical assessments.
            </span>
          </div>
        </section>
      </div>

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
