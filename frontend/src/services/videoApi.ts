const API_BASE_URL = 'http://localhost:8000'

export type JobStatus = 'queued' | 'processing' | 'completed' | 'failed'

export interface VideoUploadResponse {
  job_id: string
  session_id: string
  status: JobStatus
  original_filename: string
  message: string
}

export interface VideoMetrics {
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

export async function uploadVideo(file: File): Promise<VideoUploadResponse> {
  const formData = new FormData()
  formData.append('file', file)

  return requestJson<VideoUploadResponse>('/api/v1/videos', {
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
