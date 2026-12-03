"""API response schemas for video processing."""

from typing import Any, Literal

from pydantic import BaseModel


JobStatus = Literal["queued", "processing", "completed", "failed"]


class VideoUploadResponse(BaseModel):
    job_id: str
    session_id: str
    status: JobStatus
    original_filename: str
    message: str


class VideoJobResponse(BaseModel):
    job_id: str
    session_id: str
    status: JobStatus
    original_filename: str
    created_at: str
    updated_at: str
    error: str | None = None
    metrics: dict[str, Any] | None = None
    result_urls: dict[str, str] | None = None
