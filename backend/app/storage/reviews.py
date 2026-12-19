"""Local reviewer entries, isolated by run. Never modify the source report."""
import json
import re
from contextlib import closing
from pathlib import Path

from backend.app.config import RESULTS_DIR, UPLOAD_DIR, ALLOWED_VIDEO_EXTENSIONS
from backend.app.storage.session_repository import get_connection, utc_now


def initialize_reviews():
    with closing(get_connection()) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS run_reviews (
            session_id TEXT PRIMARY KEY REFERENCES sessions(session_id) ON DELETE CASCADE,
            live_events TEXT, revision INTEGER NOT NULL DEFAULT 0,
            notes TEXT NOT NULL DEFAULT '{}', saved_at TEXT
        )""")


def event_index(report):
    return {e["event_id"]: {"track_id": t["track_id"], "start_time": e["start_time"],
                            "end_time": e["end_time"], "body_region": e["body_region"]}
            for t in report["tracks"] for field in ("events", "slow_elbow_reviews")
            for e in t.get(field, [])}


def register_live(report):
    events = event_index(report)
    if events:
        with closing(get_connection()) as db, db:
            db.execute("INSERT INTO run_reviews(session_id,live_events) VALUES(?,?)",
                       (report["session_id"], json.dumps(events)))


def lookup(db, sid):
    row = db.execute("""SELECT s.status, u.job_id, r.live_events, r.notes, r.revision, r.saved_at
        FROM sessions s LEFT JOIN completed_uploads u USING(session_id)
        LEFT JOIN run_reviews r USING(session_id) WHERE s.session_id=?""", (sid,)).fetchone()
    if not row:
        raise KeyError(sid)
    return row


def read_reviews(sid):
    with closing(get_connection()) as db:
        row = lookup(db, sid)
        return dict(revision=row["revision"] or 0, notes=json.loads(row["notes"] or "{}"),
                    saved_at=row["saved_at"])


def save_reviews(sid, revision, notes):
    with closing(get_connection()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = lookup(db, sid)
        if (row["revision"] or 0) != revision:
            raise ValueError("Review changed in another tab. Reopen the recording.")
        if row["live_events"]:
            events = json.loads(row["live_events"])
        elif row["job_id"] and row["status"] == "completed":
            path = Path(RESULTS_DIR).resolve() / row["job_id"] / "movement.json"
            if not re.fullmatch("[a-f0-9]{32}", row["job_id"]) or path.resolve() != path:
                raise ValueError("Unsafe result path")
            report = json.loads(path.read_text(encoding="utf-8"))
            if report["session_id"] != sid:
                raise ValueError("Recording mismatch")
            events = event_index(report)
        else:
            raise ValueError("No reviewable report")
        saved = json.loads(row["notes"] or "{}")
        for eid, item in notes.items():
            if eid not in events:
                raise ValueError("Event does not belong to this run")
            if item["decision"] == "Corrected" and not item["note"].strip():
                raise ValueError("Describe the correction")
            saved[eid] = dict(events[eid], decision=item["decision"], note=item["note"])
        now = utc_now()
        db.execute("""INSERT INTO run_reviews(session_id,revision,notes,saved_at)
            VALUES(?,?,?,?) ON CONFLICT(session_id) DO UPDATE SET
            revision=excluded.revision,notes=excluded.notes,saved_at=excluded.saved_at""",
            (sid, revision+1, json.dumps(saved), now))
        return dict(revision=revision+1, notes=saved, saved_at=now)


def remove_run(sid, purge):
    """Only trusted completed_uploads keys can authorize removal of named files."""
    with closing(get_connection()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = lookup(db, sid)
        if row["status"] in ("processing", "created"):
            raise ValueError("Session may still be active")
        job = row["job_id"]
        if bool(job) != purge:
            raise ValueError("Refresh history and confirm the deletion scope")
        if job:
            if not re.fullmatch("[0-9a-f]{32}", job):
                raise ValueError("Invalid recording key")
            folder = Path(RESULTS_DIR).resolve() / job
            paths = [folder / name for name in ("annotated_video.mp4", "movement.json",
                     "landmarks.csv", "frame_summary.csv", "posture_timeline.csv")]
            paths += [Path(UPLOAD_DIR).resolve() / (job + ext) for ext in ALLOWED_VIDEO_EXTENSIONS]
            if folder.is_symlink() or any(p.is_symlink() or p.resolve() != p or
                                          (p.exists() and not p.is_file()) for p in paths):
                raise ValueError("Unexpected file layout")
            for path in paths:
                path.unlink(missing_ok=True)
            if folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
        db.execute("DELETE FROM sessions WHERE session_id=?", (sid,))
