import SessionHistory from './SessionHistory'
import { SharedSession } from './SharedSession'
import { validCode } from './sharedCode'
import { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  Clock3,
  Download,
  FileVideo,
  Film,
  LoaderCircle,
  RefreshCw,
  Upload,
  Video,
} from 'lucide-react'

import {
  getResultUrl,
  getVideoJob,
  uploadVideo,
  type VideoJobResponse,
} from '../services/videoApi'

import PostureTimeline from './PostureTimeline'
import './VideoAnalysis.css'

const MAX_UPLOAD_BYTES = 500 * 1024 * 1024

function formatSeconds(value: number): string {
  return `${value.toFixed(2)} seconds`
}

function VideoAnalysis() {
  const videoRef = useRef<HTMLVideoElement>(null)
  const queuedSeek = useRef<number | null>(null)

  const seekToTimestamp = (seconds: number) => {
    const player = videoRef.current

    if (!player || !Number.isFinite(seconds) || seconds < 0) {
      return
    }

    if (player.readyState === 0) {
      queuedSeek.current = seconds
      return
    }
    queuedSeek.current = null

    player.pause()
    player.currentTime = Number.isFinite(player.duration)
      ? Math.min(seconds, player.duration)
      : seconds

    player.scrollIntoView({
      behavior: 'smooth',
      block: 'center',
    })
  }

  const [sharedCode, setSharedCode] = useState('')
  const [consent, setConsent] = useState(false)
  const [multiPerson, setMultiPerson] = useState(true)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [jobId, setJobId] = useState<string | null>(null)
  const [job, setJob] = useState<VideoJobResponse | null>(null)
  const [uploading, setUploading] = useState(false)
  const [retry, setRetry] = useState(0)
  const [error, setError] = useState<string | null>(null)

  const jobStatus = job?.status
  useEffect(() => {
    if (!jobId || (jobStatus !== 'queued' && jobStatus !== 'processing')) {
      return
    }

    let cancelled = false
    let timeoutId: ReturnType<typeof setTimeout>

    let retries = 0
    const pollJob = async () => {
      try {
        const updatedJob = await getVideoJob(jobId)

        if (cancelled) return

        retries = 0
        setError(null)
        setJob(updatedJob)

        if (updatedJob.status === 'queued' || updatedJob.status === 'processing') {
          timeoutId = setTimeout(pollJob, 1500)
        }
      } catch (err) {
        if (cancelled) return
        if (++retries <= 3) {
          timeoutId = setTimeout(pollJob, retries * 1500)
        } else {
          setError(
            err instanceof Error ? err.message : 'Unable to retrieve processing status.',
          )
        }
      }
    }

    timeoutId = setTimeout(pollJob, 1500)

    return () => {
      cancelled = true
      clearTimeout(timeoutId)
    }
  }, [jobId, jobStatus, retry])

  const handleFileSelection = (file?: File) => {
    if (!file) return

    const allowedExtensions = ['.mp4', '.avi', '.mov', '.mkv', '.webm']
    const extension = file.name.slice(file.name.lastIndexOf('.')).toLowerCase()

    if (!allowedExtensions.includes(extension)) {
      setError('Unsupported file format. Select MP4, AVI, MOV, MKV, or WEBM.')
      return
    }

    if (file.size > MAX_UPLOAD_BYTES) {
      setError('The selected file exceeds the 500 MB upload limit.')
      return
    }

    setConsent(false)
    setSelectedFile(file)
    setError(null)
    queuedSeek.current = null
    setJob(null)
    setJobId(null)
  }

  const handleUpload = async () => {
    if (!selectedFile || uploading || !consent) return

    setUploading(true)
    setError(null)
    queuedSeek.current = null
    setJob(null)
    setJobId(null)

    try {
      const response = await uploadVideo(selectedFile, multiPerson, sharedCode)
      setJobId(response.job_id)

      // Keep the job ID even if the first status request fails.
      setJob({ ...response, created_at: '', updated_at: '', error: null, metrics: null, result_urls: null })
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Video upload failed. Check that the backend is running.',
      )
    } finally {
      setUploading(false)
    }
  }

  const handleReset = () => {
    setSelectedFile(null)
    setConsent(false)
    setJobId(null)
    queuedSeek.current = null
    setJob(null)
    setError(null)
    setUploading(false)
  }

  const isProcessing =
    job?.status === 'queued' || job?.status === 'processing'

  const results = job?.result_urls

  return (
    <div className="video-analysis-page">
      <div className="video-page-heading">
        <div>
          <div className="eyebrow">AI PROCESSING WORKSPACE</div>
          <h1>Recorded Video Analysis</h1>
          <p>
            Upload a recording and analyse body pose landmarks using the
            MediaPipe ONNX pipeline.
          </p>
        </div>

        <div className="video-api-indicator">
          <span />
          FastAPI · 127.0.0.1:8000
        </div>
      </div>

      <SessionHistory removed={id => { if (job?.session_id === id) handleReset() }} key={job?.status ?? 'idle'} busy={uploading || isProcessing} open={saved => {
        if (job && !window.confirm('Switch recordings? Export unsaved reviewer notes first.')) return
        handleReset()
        setSharedCode('')
        setJobId(saved.job_id)
        setJob(saved)
      }} />

      <section className="video-upload-panel">
        <div className="video-panel-heading">
          <div className="video-panel-icon">
            <Upload size={21} />
          </div>
          <div>
            <h2>Upload a video</h2>
            <p>Select a recording to start a real AI processing job.</p>
          </div>
        </div>

        <label className="video-drop-area">
          <input
            type="file"
            accept=".mp4,.avi,.mov,.mkv,.webm,video/*"
            onChange={(event) =>
              handleFileSelection(event.target.files?.[0])
            }
            disabled={uploading || isProcessing}
          />

          <div className="video-upload-icon">
            <FileVideo size={27} />
          </div>

          <strong>
            {selectedFile ? selectedFile.name : 'Choose a video file'}
          </strong>

          <span>
            {selectedFile
              ? `${(selectedFile.size / (1024 * 1024)).toFixed(2)} MB`
              : 'MP4, AVI, MOV, MKV or WEBM'}
          </span>

          <span className="video-select-label">
            Browse files · Maximum 500 MB
          </span>
        </label>

        <SharedSession value={sharedCode} change={setSharedCode} disabled={uploading || isProcessing} />
        <div className="posture-timeline-toolbar">
          <label htmlFor="tracking-mode">Analysis mode</label>
          <select
            id="tracking-mode"
            value={multiPerson ? 'multi' : 'single'}
            disabled={uploading || isProcessing}
            onChange={(event) => {
              setMultiPerson(event.target.value === 'multi')
              queuedSeek.current = null
              setJob(null)
              setJobId(null)
              setError(null)
            }}
          >
            <option value="single">Single detection · posture only</option>
            <option value="multi">Multi-person tracking + movement review</option>
          </select>
          {multiPerson && <span>Up to 10 detections per frame · IDs can change</span>}
        </div>

        <label className="video-upload-note">
          <input type="checkbox" checked={consent} disabled={!selectedFile || uploading || isProcessing}
            onChange={event => setConsent(event.target.checked)} />
          I have permission to process this recording locally, including guardian consent where required.
          The laptop retains uploads and results until removed.
        </label>
        <div className="video-upload-actions">
          <button
            className="video-primary-button"
            onClick={handleUpload}
            disabled={!validCode(sharedCode) || !selectedFile || !consent || uploading || isProcessing}
          >
            {uploading ? (
              <>
                <LoaderCircle className="video-spin" size={16} />
                Uploading...
              </>
            ) : (
              <>
                <Video size={16} />
                Start AI analysis
              </>
            )}
          </button>

          {(selectedFile || job) && (
            <button className="video-secondary-button" disabled={uploading} onClick={handleReset}>
              <RefreshCw size={14} />
              Clear
            </button>
          )}
        </div>

        <div className="video-upload-note">
          <AlertCircle size={14} />
          Videos are processed by your local FastAPI backend. Processing time
          depends on video duration and hardware.
        </div>
      </section>

      {error && (
        <section className="video-error-panel">
          <AlertCircle size={18} />
          <div>
            <strong>Something went wrong</strong>
            <p>{error}</p>
            {isProcessing && <button className="video-secondary-button" onClick={() => {
              setError(null)
              setRetry(value => value + 1)
            }}>Retry status</button>}
          </div>
        </section>
      )}

      {job && (
        <section className="video-results-section">
          <div className="video-results-heading">
            <div>
              <div className="eyebrow">PROCESSING JOB</div>
              <h2>Analysis status</h2>
              <p>{job.original_filename}</p>
            </div>

            <span className={`video-status status-${job.status}`}>
              {job.status === 'completed' && <CheckCircle2 size={14} />}
              {isProcessing && <LoaderCircle className="video-spin" size={14} />}
              {job.status === 'failed' && <AlertCircle size={14} />}
              {job.status.toUpperCase()}
            </span>
          </div>

          <div className="video-job-id">
            <span>Job ID</span>
            <code>{job.job_id}</code>
            <span>Observation Session ID</span>
            <code>{job.session_id}</code>
          </div>

          {isProcessing && (
            <div className="video-processing-panel">
              <LoaderCircle className="video-spin" size={22} />
              <div>
                <strong>
                  {job.status === 'queued'
                    ? 'Waiting for processing to start'
                    : 'MediaPipe is processing your video'}
                </strong>
                <p>
                  The backend is analysing video frames and extracting pose
                  landmarks. This may take several minutes for longer videos.
                </p>
              </div>
            </div>
          )}

          {job.status === 'failed' && (
            <div className="video-error-panel">
              <AlertCircle size={18} />
              <div>
                <strong>Processing failed</strong>
                <p>{job.error || 'The backend could not process this video.'}</p>
              </div>
            </div>
          )}

          {job.status === 'completed' && job.metrics && (
            <>
              <div className="video-success-panel">
                <CheckCircle2 size={19} />
                <div>
                  <strong>Video processing completed</strong>
                  <p>Results below were returned by the AI backend.</p>
                </div>
              </div>

              <div className="video-metrics-grid">
                <article>
                  <Film size={18} />
                  <span>Processed frames</span>
                  <strong>{job.metrics.processed_frames.toLocaleString()}</strong>
                </article>

                <article>
                  <Video size={18} />
                  <span>Landmark records</span>
                  <strong>{job.metrics.landmark_records.toLocaleString()}</strong>
                </article>

                <article>
                  <Clock3 size={18} />
                  <span>Processing duration</span>
                  <strong>{formatSeconds(job.metrics.elapsed_seconds)}</strong>
                </article>

                <article>
                  <RefreshCw size={18} />
                  <span>Processing speed</span>
                  <strong>{job.metrics.processing_fps.toFixed(2)} FPS</strong>
                </article>
              </div>

              <div className="video-inference-detail">
                Average inference time:{' '}
                <strong>
                  {(job.metrics.average_inference_seconds * 1000).toFixed(2)} ms
                  per frame
                </strong>
              </div>

              {results && (
                <>
                  <section className="video-output-panel">
                    <div className="video-output-heading">
                      <div>
                        <h3>Annotated video</h3>
                        <p> {job.metrics.track_count === undefined
                          ? 'Output generated by the pose-processing pipeline.'
                          : `${job.metrics.track_count} track IDs including tentative IDs. Review identity visually.`}</p>
                      </div>
                      <a
                        href={getResultUrl(results.annotated_video)}
                        download
                        className="video-download-button"
                      >
                        <Download size={15} />
                        Download video
                      </a>
                    </div>

                    <video
                      ref={videoRef}
                      onLoadedMetadata={() => {
                        if (queuedSeek.current !== null) seekToTimestamp(queuedSeek.current)
                      }}
                      className="video-preview"
                      controls
                      preload="metadata"
                      src={getResultUrl(results.annotated_video)}
                    >
                      Your browser does not support video playback.
                    </video>
                  </section>

                  {results.posture_timeline && (
                    <PostureTimeline
                      key={job.job_id}
                      movementUrl={results.movement}
                      tracked={job.metrics.track_count !== undefined}
                      timelineUrl={results.posture_timeline}
                      onSeek={seekToTimestamp}
                    />
                  )}

                  <section className="video-output-panel">
                    <h3>Analysis data exports</h3>
                    <p className="video-output-description">
                      Download the actual CSV files generated by the backend.
                    </p>

                    <div className="video-download-list">
                      <a
                        href={getResultUrl(results.landmarks)}
                        download
                        className="video-download-row"
                      >
                        <FileVideo size={17} />
                        <span>
                          <strong>Pose landmarks</strong>
                          <small>landmarks.csv</small>
                        </span>
                        <Download size={16} />
                      </a>

                      <a
                        href={getResultUrl(results.frame_summary)}
                        download
                        className="video-download-row"
                      >
                        <FileVideo size={17} />
                        <span>
                          <strong>Frame summary</strong>
                          <small>frame_summary.csv</small>
                        </span>
                        <Download size={16} />
                      </a>
                    </div>
                  </section>
                </>
              )}
            </>
          )}
        </section>
      )}
    </div>
  )
}

export default VideoAnalysis
