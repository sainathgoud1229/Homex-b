"""Offline knee/ankle periodicity audit for the Step 44 walking recording."""
import hashlib
import json
from pathlib import Path
import tempfile

from scripts.replay_arm_wrist import analyse_landmarks, clock

SESSION = "S-CONTROLLED-WALKING-001"
SOURCE = Path("data/test_videos/controlled_walking_01.mp4")
DIGEST = "02a2e36b5bfcc191d0faa28e123e0ec675f0052b36cc3caa5b7460ae39461f19"
JOINTS = ("left_knee", "right_knee", "left_ankle", "right_ankle")


def analyse(history, times, fps, session, *, synthetic=False):
    """Each track and joint is evaluated separately. Never join short runs."""
    return analyse_landmarks(history, times, fps, session, JOINTS, synthetic)


def verify_target(rows):
    target = [r for r in rows if r["track_id"] == 2]
    if len(target) != 4 or {r["landmark"] for r in target} != set(JOINTS):
        raise ValueError("Missing or duplicate Track 2 joint report")
    for row in target:
        if row["target_states"].get("target_observation_available") != 58:
            raise ValueError("Track 2 eligibility changed from Step 44.9")
        if (row["visible"] > 58 or row["events"] or
                row["summary"]["analysis_status"] != "insufficient_continuous_observation"):
            raise ValueError("Track 2 cannot support a three-second run at 24 fps")


def main():
    import cv2
    from src.vision.multi_person_pipeline import MultiPersonPosePipeline

    with SOURCE.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != DIGEST:
        raise ValueError("Source differs from Step 44 recording")
    fps, times = clock(SOURCE)
    if len(times) != 489 or abs(fps - 24) > 1e-6:
        raise ValueError("Expected 489 frames at 24 fps")
    print("Source verified. Replaying 489 frames at 24 fps.", flush=True)
    pipe = MultiPersonPosePipeline("models/person_detection_mediapipe_2023mar.onnx",
                                   "models/pose_estimation_mediapipe_2023mar.onnx")
    cap = cv2.VideoCapture(str(SOURCE))
    history = []
    try:
        for i in range(len(times)):
            ok, frame = cap.read()
            if not ok:
                raise ValueError(f"Cannot decode frame {i}")
            _, people, _ = pipe.process_frame(frame)
            history.append([dict(p, landmarks=[
                dict(pt) for pt in p["landmarks"]
                if pt["landmark_name"] in (*JOINTS, "left_shoulder", "right_shoulder")
            ]) for p in people if p["track_id"] is not None])
        if cap.read()[0]:
            raise ValueError("Extra decoded frames")
    finally:
        cap.release()

    rows = analyse(history, times, fps, SESSION)
    verify_target(rows)
    print("[PASS] Track 2 retained 58 eligible observations. All four signals are too short.")
    folder = Path(tempfile.mkdtemp(prefix="scarb458-", dir=Path.home()))
    path = folder / "lower_body_replay.json"
    data = dict(session_id=SESSION, source_sha256=digest, fps=fps, frames=len(times),
                identity_verified=False, accuracy_verified=False, review_required=True,
                method="shoulder_relative_2d_joint_position", tracks_by_joint=rows)
    path.write_text(json.dumps(data, indent=2, allow_nan=False))
    print("Report:", path)
    print("ID joint visible normalized smoothed longest_seconds status candidates")
    for row in rows:
        summary = row["summary"]
        print(row["track_id"], row["landmark"], row["visible"], row["normalized"],
              row["smoothed"], row["longest_seconds"], summary["analysis_status"],
              len(row["events"]))
        if summary["eligible_signal_runs"]:
            print("  Rejections:", summary["evidence_rejection_reasons"])
        for event in row["events"]:
            print("  Review:", event["start_seconds"], event["end_seconds"],
                  event["frequency_hz"], "Hz", event["cycle_count"], "cycles")
    print("Joint signals with eligible runs:",
          sum(bool(r["summary"]["eligible_signal_runs"]) for r in rows), "/", len(rows))
    print("Total joint candidates:", sum(len(r["events"]) for r in rows))
    print("No gait classification or identity verification performed.")


if __name__ == "__main__":
    main()
