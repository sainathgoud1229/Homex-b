"""SAACHIVYA MEDICAL FastAPI application."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.video import router as video_router
from backend.app.api.live import router as live_router
from backend.app.api.reviews import router as reviews_router
from backend.app.storage.reviews import initialize_reviews
from backend.app.api.sessions import router as sessions_router
from backend.app.config import CORS_ORIGINS
from backend.app.storage.session_repository import initialize_database
from backend.app.storage.history import initialize_history


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize persistent storage during application startup."""
    initialize_database()
    initialize_history()
    initialize_reviews()
    yield


app = FastAPI(
    title="SAACHIVYA MEDICAL API",
    description=(
        "Local human movement observation "
        "and analytics API."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "SAACHIVYA MEDICAL API",
    }


app.include_router(
    video_router,
    prefix="/api/v1",
)

app.include_router(
    live_router,
    prefix="/api/v1",
)

app.include_router(
    sessions_router,
    prefix="/api/v1",
)
app.include_router(reviews_router, prefix="/api/v1")
