
"""WebSocket endpoint for real-time camera pose observation."""

import asyncio
import time

import cv2
import numpy as np
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.app.config import PERSON_MODEL, POSE_MODEL
from backend.app.storage.session_repository import (
    create_session,
    get_session,
    update_session,
    utc_now,
)
from src.vision.pose_pipeline import (
    PosePipeline,
    BODY_LANDMARK_INDICES,
)
from src.analytics.posture_estimator import PostureEstimator


router = APIRouter(tags=["Live Monitoring"])

MAX_FRAME_BYTES = 2 * 1024 * 1024
MAX_FRAME_WIDTH = 960
JPEG_QUALITY = 75


def format_elapsed_timestamp(seconds: float) -> str:
    """Format elapsed session time as HH:MM:SS.mmm."""
    milliseconds = max(0, int(seconds * 1000))

    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1000)

    return (
        f"{hours:02d}:{minutes:02d}:"
        f"{whole_seconds:02d}.{milliseconds:03d}"
    )


@router.websocket("/live/ws")
async def live_monitoring(websocket: WebSocket):
    """Receive camera frames and return session-linked pose observations."""

    await websocket.accept()

    session = None
    frame_index = 0
    final_status = "closed"
    close_reason = "client_disconnected"

    try:
        # Create a database session for this live observation.
        session = await asyncio.to_thread(
            create_session,
            source_type="live_camera",
            metadata={
                "source": "browser_camera",
                "frames_processed": 0,
            },
        )

        session_started_at = utc_now()
        session_started_monotonic = time.monotonic()

        await asyncio.to_thread(
            update_session,
            session["session_id"],
            status="processing",
            started_at=session_started_at,
        )

        # Initialize the existing pose pipeline once per connection.
        try:
            pipeline = await asyncio.to_thread(
                PosePipeline,
                person_model_path=PERSON_MODEL,
                pose_model_path=POSE_MODEL,
            )
        except Exception as exc:
            final_status = "failed"
            close_reason = "model_initialization_failed"

            await websocket.send_json({
                "type": "error",
                "session_id": session["session_id"],
                "message": f"Could not initialize pose models: {exc}",
            })

            await websocket.close(code=1011)
            return

        await websocket.send_json({
            "type": "connected",
            "session_id": session["session_id"],
            "started_at": session_started_at,
            "message": "Live pose observation is ready.",
        })

        posture_estimator = PostureEstimator()

        # Receive and process camera frames.
        while True:
            frame_bytes = await websocket.receive_bytes()

            if not frame_bytes:
                await websocket.send_json({
                    "type": "error",
                    "message": "Received an empty frame.",
                })
                continue

            if len(frame_bytes) > MAX_FRAME_BYTES:
                await websocket.send_json({
                    "type": "error",
                    "message": "Frame exceeds the 2 MB limit.",
                })
                continue

            encoded_frame = np.frombuffer(
                frame_bytes,
                dtype=np.uint8,
            )
            frame = cv2.imdecode(
                encoded_frame,
                cv2.IMREAD_COLOR,
            )

            if frame is None:
                await websocket.send_json({
                    "type": "error",
                    "message": "Could not decode the camera frame.",
                })
                continue

            # Resize large frames to reduce inference cost.
            height, width = frame.shape[:2]

            if width > MAX_FRAME_WIDTH:
                scale = MAX_FRAME_WIDTH / width
                frame = cv2.resize(
                    frame,
                    (MAX_FRAME_WIDTH, int(height * scale)),
                    interpolation=cv2.INTER_AREA,
                )

            try:
                annotated, landmarks, summary = await asyncio.to_thread(
                    pipeline.process_frame,
                    frame,
                )

                # Generate posture observations from pose landmarks.
                posture = posture_estimator.estimate(landmarks)

                summary["posture"] = posture

                posture_label = (
                    posture["hand_raise_status"]
                    .replace("_", " ")
                    .title()
                )

                cv2.putText(
                    annotated,
                    f"Posture: {posture_label}",
                    (10, max(25, annotated.shape[0] - 20)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (0, 255, 255),
                    2,
                    cv2.LINE_AA,
                )

                success, output_buffer = cv2.imencode(
                    ".jpg",
                    annotated,
                    [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY],
                )

                if not success:
                    raise RuntimeError(
                        "Could not encode the annotated frame."
                    )

                elapsed_seconds = (
                    time.monotonic() - session_started_monotonic
                )
                timestamp = format_elapsed_timestamp(elapsed_seconds)

                # Remove individual facial coordinates at
                # the public WebSocket response boundary.
                body_landmarks = [
                    record
                    for record in landmarks
                    if int(record["landmark_index"])
                    in BODY_LANDMARK_INDICES
                ]

                public_summary = {
                    **summary,
                    "landmarks_detected": sum(
                        bool(record.get("observable", False))
                        for record in body_landmarks
                    ),
                    "landmarks_expected": len(
                        BODY_LANDMARK_INDICES
                    ),
                }

                # Send structured observation metadata first.
                await websocket.send_json({
                    "type": "result",
                    "session_id": session["session_id"],
                    "frame_index": frame_index,
                    "timestamp": timestamp,
                    "timestamp_seconds": round(elapsed_seconds, 3),
                    "summary": public_summary,
                    "landmarks": body_landmarks,
                })

                # Send the annotated frame as a binary JPEG message.
                await websocket.send_bytes(
                    output_buffer.tobytes()
                )

                frame_index += 1

            except Exception as exc:
                await websocket.send_json({
                    "type": "error",
                    "session_id": session["session_id"],
                    "message": f"Frame processing failed: {exc}",
                })

    except WebSocketDisconnect:
        close_reason = "client_disconnected"
        print(
            "Live monitoring disconnected: "
            f"{session['session_id'] if session else 'no-session'}"
        )

    except Exception as exc:
        final_status = "failed"
        close_reason = "connection_error"

        print(f"Live monitoring WebSocket error: {exc}")

        try:
            await websocket.close(code=1011)
        except Exception:
            pass


    finally:
        # Finalize the session even when the WebSocket disconnects.
        # Use synchronous SQLite calls so cleanup does not depend
        # on an asynchronous worker surviving WebSocket cancellation.
        if session is not None:
            try:
                current_session = get_session(session["session_id"])

                metadata = (
                    current_session.get("metadata", {})
                    if current_session
                    else {}
                )

                metadata.update({
                    "frames_processed": frame_index,
                    "close_reason": close_reason,
                })

                updated_session = update_session(
                    session["session_id"],
                    status=final_status,
                    ended_at=utc_now(),
                    metadata=metadata,
                )

                if updated_session is None:
                    raise RuntimeError(
                        "Session record was not found during finalization."
                    )

                print(
                    f"Live session closed: {session['session_id']} "
                    f"| status={final_status} "
                    f"| frames={frame_index}"
                )

            except Exception as exc:
                print(
                    f"Could not finalize live session "
                    f"{session['session_id']}: {exc}"
                )
