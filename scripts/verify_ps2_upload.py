"""Run from the project root on the existing authorised controlled walking sample."""
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.config import PERSON_MODEL, POSE_MODEL
from src.analytics.tracked_upload import process_tracked_video
from src.analytics.video_encoder import encode_browser_video
from src.analytics.session_movement import source_clock_ok


def verify():
    source = Path("data/test_videos/controlled_walking_01.mp4")
    with source.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != "02a2e36b5bfcc191d0faa28e123e0ec675f0052b36cc3caa5b7460ae39461f19":
        raise ValueError("Unexpected video. Use the original controlled walking file.")
    print("Source verified. Running real pose inference locally.", flush=True)
    with TemporaryDirectory(prefix="scarb-ps2-") as tmp:
        root = Path(tmp)
        result = process_tracked_video(
            input_video=source, person_model=PERSON_MODEL, pose_model=POSE_MODEL,
            output_video=root/"raw.mp4", landmark_csv=root/"points.csv",
            frame_summary_csv=root/"frames.csv", session_id="S-CONTROLLED-WALKING-001",
            inference_width=1280, timeline_csv=root/"timeline.csv")
        report = json.loads((root/"movement.json").read_text())
        if report.get("warning"):
            raise ValueError(report["warning"])
        encode_browser_video(root/"raw.mp4", root/"browser.mp4")
        if not source_clock_ok(root/"browser.mp4", 24, 489):
            raise ValueError("Annotated playback clock mismatch")
        with (root/"timeline.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        ids = {int(r["track_id"]) for r in rows}
        if ids != {r["track_id"] for r in report["tracks"]}:
            raise ValueError("Report and timeline differ")
        if result["processed_frames"] != 489 or report["frames"] != 489:
            raise ValueError("Unexpected frame count")
        print("Track IDs", sorted(ids), "Frames", result["processed_frames"])
        for track in report["tracks"]:
            tid = track["track_id"]
            group = [r for r in rows if int(r["track_id"]) == tid]
            cursor = 0
            confirmed = 0
            for r in group:
                if int(r["start_frame"]) != cursor:
                    raise ValueError("Timeline contains a gap or overlap")
                cursor += int(r["frame_count"])
                if cursor != int(r["end_frame"])+1:
                    raise ValueError("Invalid interval")
                if r["hand_raise_status"] not in ("track_unavailable","track_tentative","pose_requires_review"):
                    confirmed += int(r["frame_count"])
            if cursor != 489:
                raise ValueError("Incomplete track timeline")
            print(f"ID {tid:03} | confirmed {confirmed} | analysable {track['analysable_seconds']:.3f}s "
                  f"| candidates {track['candidate_count']}")
            if tid == 2 and (confirmed != 58 or track["events_per_minute"] is not None):
                raise ValueError("Track 2 differs from baseline or short signal treated as analysable")
        if 2 not in ids or len(ids) != 9:
            raise ValueError("Tracking differed from previous replay. Verify model and version.")
        print("PASS: 489 frames, 9 track IDs, Track 2 baseline and video timing verified.")
        print("Still check track identity and the Review track selector visually.")


if __name__ == "__main__":
    verify()
