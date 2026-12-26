"""Background video processing service."""

from datetime import datetime, timezone
from pathlib import Path
import re
from threading import Lock

import cv2
import pandas as pd

from src.analytics.video_pose_processor import process_video
from src.analytics.video_encoder import encode_browser_video
from src.analytics.posture_timeline import build_posture_timeline

from backend.app.storage.history import complete_upload, restore_upload
from backend.app.config import (
    PERSON_MODEL,
    POSE_MODEL,
    RESULTS_DIR,
    UPLOAD_DIR,
    ALLOWED_VIDEO_EXTENSIONS,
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
        if job and job["status"] != "completed":
            return job.copy()
    return restore_upload(job_id)


def update_job(job_id: str, **changes) -> None:
    with JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id].update(changes)
            JOBS[job_id]["updated_at"] = current_time()


def process_video_job(
    job_id: str,
    session_id: str,
    input_path: str,
    *, multi_person: bool = False, shared_session_id: str | None = None,
) -> None:
    """Run ONNX video processing and synchronize session status."""

    update_job(job_id, status="processing")

    result_dir = RESULTS_DIR / job_id
    created_results = False

    raw_video = result_dir / "annotated_video_raw.mp4"
    output_video = result_dir / "annotated_video.mp4"
    landmark_csv = result_dir / "landmarks.csv"
    frame_summary_csv = result_dir / "frame_summary.csv"
    posture_timeline_csv = result_dir / "posture_timeline.csv"

    try:
        result_dir.mkdir(parents=True, exist_ok=False)
        created_results = True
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

        processor = process_video
        extra = {}
        if multi_person:
            from src.analytics.tracked_upload import process_tracked_video
            processor = process_tracked_video
            if shared_session_id:
                extra["shared_session_id"] = shared_session_id
            extra["timeline_csv"] = posture_timeline_csv

        result = processor(
            **extra,
            input_video=input_path,
            person_model=PERSON_MODEL,
            pose_model=POSE_MODEL,
            output_video=raw_video,
            landmark_csv=landmark_csv,
            frame_summary_csv=frame_summary_csv,
            session_id=session_id,
            inference_width=1280,
            max_frames=None,
        )

        if not multi_person:
            # Generate timestamped posture observation intervals.
            capture = cv2.VideoCapture(str(raw_video))

            try:
                if not capture.isOpened():
                    raise RuntimeError("Cannot open annotated video for timeline generation.")

                source_fps = float(capture.get(cv2.CAP_PROP_FPS))
            finally:
                capture.release()

            frame_data = pd.read_csv(frame_summary_csv)

            posture_timeline = build_posture_timeline(
                frames=frame_data,
                fps=source_fps,
            )

            posture_timeline.to_csv(
                posture_timeline_csv,
                index=False,
            )

        # Encode the annotated output for browser playback.
        encode_browser_video(
            input_path=raw_video,
            output_path=output_video,
        )

        # Remove the intermediate file only after successful encoding.
        raw_video.unlink(missing_ok=True)


        metrics = {
            "processed_frames": result["processed_frames"],
            "landmark_records": result["landmark_records"],
            "elapsed_seconds": result["elapsed_seconds"],
            "processing_fps": result["processing_fps"],
            "average_inference_seconds": (
                result["average_inference_seconds"]
            ),
        }

        if multi_person:
            metrics["track_count"] = result["track_count"]

        complete_upload(session_id, job_id, metrics, multi_person)
        with JOBS_LOCK:
            JOBS.pop(job_id, None)

    except Exception as exc:
        error_message = f"{type(exc).__name__}: {exc}"
        # Failed jobs have no completed_uploads row. Their copies would otherwise
        # remain on disk after deleting the failed history entry.
        if re.fullmatch(r"[0-9a-f]{32}", job_id):
            source = Path(input_path)
            cleanup = []
            if source.parent == UPLOAD_DIR and source.stem == job_id and source.suffix in ALLOWED_VIDEO_EXTENSIONS:
                cleanup.append(source)
            if created_results and not result_dir.is_symlink():
                cleanup.extend([raw_video, output_video, landmark_csv, frame_summary_csv,
                                posture_timeline_csv, result_dir / "movement.json",
                                result_dir / "annotated_video.encoding.mp4"])
            for path in cleanup:
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    error_message += " Local cleanup incomplete. Check the failed job folder."
            if created_results:
                try:
                    result_dir.rmdir()
                except OSError:
                    error_message += " Check remaining local results."

        update_job(job_id, status="failed", error=error_message)
        update_session(
            session_id,
            status="failed",
            ended_at=current_time(),
            metadata={
                "shared_session_id": shared_session_id,
                "processing_error": error_message,
            },
        )
