"""Application configuration and project paths."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_DIR = PROJECT_ROOT / "models"

PERSON_MODEL = MODEL_DIR / "person_detection_mediapipe_2023mar.onnx"
POSE_MODEL = MODEL_DIR / "pose_estimation_mediapipe_2023mar.onnx"

BACKEND_DIR = PROJECT_ROOT / "backend"
UPLOAD_DIR = BACKEND_DIR / "uploads"
RESULTS_DIR = BACKEND_DIR / "results"

MAX_UPLOAD_BYTES = 500 * 1024 * 1024

ALLOWED_VIDEO_EXTENSIONS = {
    ".mp4",
    ".avi",
    ".mov",
    ".mkv",
    ".webm",
}

CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

# Local SQLite session database
SESSION_DB_PATH = BACKEND_DIR / "sessions.sqlite3"
