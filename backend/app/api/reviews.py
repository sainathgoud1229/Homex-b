from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.storage.reviews import read_reviews, save_reviews, remove_run

router = APIRouter(tags=["Local reviews"])


class Decision(BaseModel):
    decision: Literal["Pending", "Supported", "Dismissed", "Corrected", "Uncertain"]
    note: str = Field(max_length=1000)


class Edits(BaseModel):
    revision: int = Field(ge=0)
    notes: dict[str, Decision] = Field(min_length=1, max_length=5000)


def checked(action, *args):
    try:
        return action(*args)
    except KeyError:
        raise HTTPException(404, "Run or report unavailable")
    except ValueError:
        raise HTTPException(409, "Review conflict or invalid run. Refresh and retry.")
    except OSError:
        raise HTTPException(409, "File operation incomplete. Close playback and retry.")


@router.get("/sessions/{sid}/reviews")
def load(sid: str):
    return checked(read_reviews, sid)


@router.post("/sessions/{sid}/reviews")
def save(sid: str, edits: Edits):
    return checked(save_reviews, sid, edits.revision, edits.model_dump()["notes"])


@router.delete("/sessions/{sid}")
def delete(sid: str, scope: Literal["record", "record-and-files"]):
    checked(remove_run, sid, scope == "record-and-files")
    return {"session_id": sid, "deleted": True}
