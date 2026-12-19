"""Video upload, processing status and result download endpoints."""

from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    BackgroundTasks,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from src.analytics.shared_session import shared_code
from fastapi.responses import FileResponse

from backend.app.config import (
    ALLOWED_VIDEO_EXTENSIONS,
    MAX_UPLOAD_BYTES,
    RESULTS_DIR,
    UPLOAD_DIR,
)
from backend.app.schemas.video import (
    VideoJobResponse,
    VideoUploadResponse,
)
from backend.app.services.video_service import (
    create_job,
    get_job,
    process_video_job,
)
from backend.app.storage.history import history
from backend.app.storage.session_repository import (
    create_session,
    delete_session,
)


router = APIRouter(tags=["Video Analysis"])


@router.get("/observation-history")
def observation_history():
    return history()


def serialize_job(job: dict) -> VideoJobResponse:
    job_id = job["job_id"]

    result_urls = None

    if job["status"] == "completed":
        result_urls = {
            "annotated_video": f"/api/v1/videos/{job_id}/files/annotated_video",
            "landmarks": f"/api/v1/videos/{job_id}/files/landmarks",
            "frame_summary": f"/api/v1/videos/{job_id}/files/frame_summary",
        }

    if result_urls is not None and "posture_timeline" in (job.get("files") or {}):
        result_urls["posture_timeline"] = (
            f"/api/v1/videos/{job_id}/files/posture_timeline"
        )

    if result_urls is not None and "movement" in (job.get("files") or {}):
        result_urls["movement"] = f"/api/v1/videos/{job_id}/files/movement"

    return VideoJobResponse(
        job_id=job_id,
        session_id=job["session_id"],
        status=job["status"],
        original_filename=job["original_filename"],
        created_at=job["created_at"],
        updated_at=job["updated_at"],
        error=job["error"],
        metrics=job["metrics"],
        result_urls=result_urls,
    )


@router.post(
    "/videos",
    response_model=VideoUploadResponse,
    status_code=202,
)
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    multi_person: bool = False,
    shared_session_id: str | None = Form(None),
):
    """Validate and save a video, then create its observation session."""

    try:
        code = shared_code(shared_session_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    original_filename = Path(file.filename or "").name
    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported video format.",
        )

    job_id = uuid4().hex
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    input_path = UPLOAD_DIR / f"{job_id}{extension}"
    total_bytes = 0

    try:
        with input_path.open("wb") as destination:
            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                total_bytes += len(chunk)

                if total_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="Video exceeds the 500 MB upload limit.",
                    )

                destination.write(chunk)

    except Exception:
        input_path.unlink(missing_ok=True)
        raise

    finally:
        await file.close()

    if total_bytes == 0:
        input_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty.",
        )

    session = None

    try:
        session = create_session(
            source_type="uploaded_video",
            original_filename=original_filename,
            metadata={
                "shared_session_id": code,
                "job_id": job_id,
                "file_extension": extension,
                "file_size_bytes": total_bytes,
                "multi_person": multi_person,
            },
        )

        session_id = session["session_id"]

        create_job(
            job_id=job_id,
            session_id=session_id,
            original_filename=original_filename,
            input_path=str(input_path),
        )

    except Exception:
        input_path.unlink(missing_ok=True)

        if session is not None:
            delete_session(session["session_id"])

        raise HTTPException(
            status_code=500,
            detail="Could not create the video observation session.",
        )

    background_tasks.add_task(
        process_video_job,
        job_id,
        session_id,
        str(input_path),
        **({"shared_session_id": code} if code else {}),
        **({"multi_person": True} if multi_person else {}),
    )

    return VideoUploadResponse(
        job_id=job_id,
        session_id=session_id,
        status="queued",
        original_filename=original_filename,
        message="Video uploaded successfully. Processing has been queued.",
    )


@router.get(
    "/videos/{job_id}",
    response_model=VideoJobResponse,
)
def video_job_status(job_id: str):
    job = get_job(job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Video job not found.",
        )

    return serialize_job(job)


@router.get("/videos/{job_id}/files/{file_type}")
def download_video_result(job_id: str, file_type: str):
    job = get_job(job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Video job not found.",
        )

    if job["status"] != "completed":
        raise HTTPException(
            status_code=409,
            detail="Video processing has not completed.",
        )

    allowed_files = {
        "movement": ("movement", "application/json"),
        "annotated_video": ("annotated_video", "video/mp4"),
        "landmarks": ("landmarks", "text/csv"),
        "frame_summary": ("frame_summary", "text/csv"),
        "posture_timeline": ("posture_timeline", "text/csv"),
    }

    if file_type not in allowed_files:
        raise HTTPException(
            status_code=404,
            detail="Unknown result file.",
        )

    file_key, media_type = allowed_files[file_type]
    file_value = (job.get("files") or {}).get(file_key)

    if not file_value:
        raise HTTPException(
            status_code=404,
            detail="Result file not available.",
        )

    file_path = Path(file_value).resolve()
    expected_directory = (RESULTS_DIR / job_id).resolve()

    if file_path.parent != expected_directory or not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Result file not found.",
        )

    return FileResponse(
        path=file_path,
        media_type=media_type,
        filename=file_path.name,
    )
