const API_BASE_URL = 'http://127.0.0.1:8000'

export type JobStatus = 'queued' | 'processing' | 'completed' | 'failed'

export interface VideoUploadResponse {
  job_id: string
  session_id: string
  status: JobStatus
  original_filename: string
  message: string
}

export interface VideoMetrics {
  track_count?: number
  processed_frames: number
  landmark_records: number
  elapsed_seconds: number
  processing_fps: number
  average_inference_seconds: number
}

export interface VideoJobResponse {
  job_id: string
  session_id: string
  status: JobStatus
  original_filename: string
  created_at: string
  updated_at: string
  error: string | null
  metrics: VideoMetrics | null
  result_urls: {
    annotated_video: string
    landmarks: string
    frame_summary: string
    posture_timeline?: string
    movement?: string
  } | null
}

async function requestJson<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, options)

  if (!response.ok) {
    const message = await response.text()
    throw new Error(message || `API request failed: HTTP ${response.status}`)
  }

  return response.json() as Promise<T>
}

export async function uploadVideo(file: File, multiPerson = false, sharedCode = ''): Promise<VideoUploadResponse> {
  const formData = new FormData()
  formData.append('file', file)
  if (sharedCode) formData.append('shared_session_id', sharedCode)

  return requestJson<VideoUploadResponse>(multiPerson ? '/api/v1/videos?multi_person=true' : '/api/v1/videos', {
    method: 'POST',
    body: formData,
  })
}

export async function getVideoJob(
  jobId: string,
): Promise<VideoJobResponse> {
  return requestJson<VideoJobResponse>(
    `/api/v1/videos/${encodeURIComponent(jobId)}`,
  )
}

export function getResultUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) {
    return path
  }

  return `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`
}


export interface PostureInterval {
  track_id?: number
  session_id: string
  start_frame: number
  end_frame: number
  start_seconds: number
  end_seconds: number
  duration_seconds: number
  hand_raise_status: string
  frame_count: number
}

export async function getPostureTimeline(
  path: string,
  signal?: AbortSignal,
): Promise<PostureInterval[]> {
  const response = await fetch(getResultUrl(path), { signal })

  if (!response.ok) {
    throw new Error(`Timeline request failed: HTTP ${response.status}`)
  }

  const csv = await response.text()
  const lines = csv.trim().split(/\r?\n/).filter(Boolean)

  if (lines.length === 0) return []

  const headers = lines[0].split(',').map((value) => value.trim())

  const required = [
    'session_id',
    'start_frame',
    'end_frame',
    'start_seconds',
    'end_seconds',
    'duration_seconds',
    'hand_raise_status',
    'frame_count',
  ]

  for (const field of required) {
    if (!headers.includes(field)) {
      throw new Error(`Missing timeline field: ${field}`)
    }
  }

  return lines.slice(1).map((line, index) => {
    const values = line.split(',').map((value) => value.trim())

    if (values.length !== headers.length) {
      throw new Error(`Invalid timeline row: ${index + 2}`)
    }

    const row = Object.fromEntries(
      headers.map((header, i) => [header, values[i]]),
    )

    const interval: PostureInterval = {
      ...(headers.includes('track_id') ? { track_id: Number(row.track_id) } : {}),
      session_id: row.session_id,
      start_frame: Number(row.start_frame),
      end_frame: Number(row.end_frame),
      start_seconds: Number(row.start_seconds),
      end_seconds: Number(row.end_seconds),
      duration_seconds: Number(row.duration_seconds),
      hand_raise_status: row.hand_raise_status || 'unknown',
      frame_count: Number(row.frame_count),
    }

    const numbers = [
      interval.start_frame,
      interval.end_frame,
      interval.start_seconds,
      interval.end_seconds,
      interval.duration_seconds,
      interval.frame_count,
    ]

    if (
      (interval.track_id !== undefined &&
        (!Number.isSafeInteger(interval.track_id) || interval.track_id < 1)) ||
      numbers.some((value) => !Number.isFinite(value) || value < 0) ||
      !Number.isInteger(interval.start_frame) ||
      !Number.isInteger(interval.end_frame) ||
      !Number.isInteger(interval.frame_count) ||
      interval.end_frame < interval.start_frame ||
      interval.end_seconds < interval.start_seconds ||
      interval.frame_count !== interval.end_frame - interval.start_frame + 1
    ) {
      throw new Error(`Invalid posture interval: ${index + 2}`)
    }

    return interval
  })
}

export interface HistoryRun {
  session_id: string
  shared_session_id: string
  original_filename: string | null
  created_at: string
  status: string
  source_type: string
  job_id: string | null
  missing_files: boolean
}

export function getHistory() {
  return requestJson<HistoryRun[]>('/api/v1/observation-history')
}

export interface ReviewNote {
  decision: string
  note: string
  track_id?: number
  start_time?: string
  end_time?: string
  body_region?: string
}
interface SavedReviews {
  notes: Record<string, ReviewNote>
  revision: number
  saved_at: string | null
}
const sessionPath = (id: string) => '/api/v1/sessions/' + encodeURIComponent(id)
export const loadReviews = (id: string) => requestJson<SavedReviews>(sessionPath(id) + '/reviews')
export const saveReviews = (id: string, revision: number, notes: Record<string, ReviewNote>) =>
  requestJson<SavedReviews>(sessionPath(id) + '/reviews', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ revision, notes }),
  })
export const deleteRun = (id: string, files: boolean) =>
  requestJson(sessionPath(id) + '?scope=' + (files ? 'record-and-files' : 'record'), { method: 'DELETE' })
