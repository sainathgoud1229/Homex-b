"""Observation session management endpoints."""

from fastapi import APIRouter, HTTPException, Query

from backend.app.schemas.session import (
    SessionCreateRequest,
    SessionResponse,
    SessionUpdateRequest,
)
from backend.app.storage.session_repository import (
    create_session,
    delete_session,
    get_session,
    list_sessions,
    update_session,
)


router = APIRouter(tags=["Sessions"])


@router.post(
    "/sessions",
    response_model=SessionResponse,
    status_code=201,
)
def create_observation_session(
    request: SessionCreateRequest,
):
    return create_session(
        source_type=request.source_type,
        original_filename=request.original_filename,
        metadata=request.metadata,
    )


@router.get(
    "/sessions",
    response_model=list[SessionResponse],
)
def get_observation_sessions(
    limit: int = Query(default=50, ge=1, le=500),
):
    return list_sessions(limit=limit)


@router.get(
    "/sessions/{session_id}",
    response_model=SessionResponse,
)
def get_observation_session(session_id: str):
    session = get_session(session_id)

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Observation session not found.",
        )

    return session


@router.patch(
    "/sessions/{session_id}",
    response_model=SessionResponse,
)
def update_observation_session(
    session_id: str,
    request: SessionUpdateRequest,
):
    changes = request.model_dump(exclude_unset=True)

    session = update_session(
        session_id,
        **changes,
    )

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Observation session not found.",
        )

    return session


@router.delete("/sessions/{session_id}")
def delete_observation_session(session_id: str):
    deleted = delete_session(session_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Observation session not found.",
        )

    return {
        "message": "Observation session deleted.",
        "session_id": session_id,
    }
