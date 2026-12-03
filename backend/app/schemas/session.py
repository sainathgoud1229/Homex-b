"""Request and response schemas for observation sessions."""

from typing import Any, Literal

from pydantic import BaseModel, Field


SessionSource = Literal["live_camera", "uploaded_video"]

SessionStatus = Literal[
    "created",
    "processing",
    "completed",
    "failed",
    "closed",
]


class SessionCreateRequest(BaseModel):
    source_type: SessionSource
    original_filename: str | None = Field(
        default=None,
        max_length=255,
    )
    metadata: dict[str, Any] = Field(default_factory=dict)


class SessionUpdateRequest(BaseModel):
    status: SessionStatus | None = None
    started_at: str | None = None
    ended_at: str | None = None
    original_filename: str | None = Field(
        default=None,
        max_length=255,
    )
    metadata: dict[str, Any] | None = None


class SessionResponse(BaseModel):
    session_id: str
    source_type: SessionSource
    status: SessionStatus
    original_filename: str | None
    created_at: str
    updated_at: str
    started_at: str | None
    ended_at: str | None
    metadata: dict[str, Any]
