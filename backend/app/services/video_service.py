"""Background video processing service."""

from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from src.analytics.video_pose_processor import process_video

from backend.app.config import (
    PERSON_MODEL,
    POSE_MODEL,
    RESULTS_DIR,
)
from backend.app.storage.session_repository import (
    update_session,
)


JOBS: dict[str, dict] = {}
JOBS_LOCK = Lock()


def current_time() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_job(
    job_id: str,
    session_id: str,
    original_filename: str,
    input_path: str,
) -> dict:
    now = current_time()

    job = {
        "job_id": job_id,
        "session_id": session_id,
        "status": "queued",
        "original_filename": original_filename,
        "input_path": input_path,
        "created_at": now,
        "updated_at": now,
        "error": None,
        "metrics": None,
        "files": None,
    }

    with JOBS_LOCK:
        JOBS[job_id] = job

    return job.copy()


def get_job(job_id: str) -> dict | None:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        return job.copy() if job else None


def update_job(job_id: str, **changes) -> None:
    with JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id].update(changes)
            JOBS[job_id]["updated_at"] = current_time()


def process_video_job(
    job_id: str,
    session_id: str,
    input_path: str,
) -> None:
    """Run ONNX video processing and synchronize session status."""

    update_job(job_id, status="processing")

    result_dir = RESULTS_DIR / job_id
    result_dir.mkdir(parents=True, exist_ok=True)

    output_video = result_dir / "annotated_video.mp4"
    landmark_csv = result_dir / "landmarks.csv"
    frame_summary_csv = result_dir / "frame_summary.csv"

    try:
        update_session(
            session_id,
            status="processing",
            started_at=current_time(),
        )

        if not PERSON_MODEL.is_file():
            raise FileNotFoundError(
                f"Person detection model not found: {PERSON_MODEL}"
            )

        if not POSE_MODEL.is_file():
            raise FileNotFoundError(
                f"Pose estimation model not found: {POSE_MODEL}"
            )

        result = process_video(
            input_video=input_path,
            person_model=PERSON_MODEL,
            pose_model=POSE_MODEL,
            output_video=output_video,
            landmark_csv=landmark_csv,
            frame_summary_csv=frame_summary_csv,
            session_id=session_id,
            inference_width=1280,
            max_frames=None,
        )

        files = {
            "annotated_video": str(output_video),
            "landmarks": str(landmark_csv),
            "frame_summary": str(frame_summary_csv),
        }

        metrics = {
            "processed_frames": result["processed_frames"],
            "landmark_records": result["landmark_records"],
            "elapsed_seconds": result["elapsed_seconds"],
            "processing_fps": result["processing_fps"],
            "average_inference_seconds": (
                result["average_inference_seconds"]
            ),
        }

        update_session(
            session_id,
            status="completed",
            ended_at=current_time(),
        )

        update_job(
            job_id,
            status="completed",
            metrics=metrics,
            files=files,
        )

    except Exception as exc:
        error_message = f"{type(exc).__name__}: {exc}"

        update_job(
            job_id,
            status="failed",
            error=error_message,
        )

        update_session(
            session_id,
            status="failed",
            ended_at=current_time(),
            metadata={
                "processing_error": error_message,
            },
        )
