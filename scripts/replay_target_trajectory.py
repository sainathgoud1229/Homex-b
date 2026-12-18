"""Run from homfx using python -m scripts.replay_target_trajectory."""
import hashlib
import math
from pathlib import Path

from src.analytics.movement_features import MovementFeatureExtractor

from src.analytics.temporal_smoothing import TemporalSmoother
from src.events.repetition_detector import RepetitionDetector
from src.analytics.target_trajectory import extract_target_trajectory


def audit_normalization(rows):
    features, stats = MovementFeatureExtractor(24).extract(rows)
    points = {(r["frame_index"], r["landmark_name"]): r for r in rows}
    if len(points) != len(rows) or len(features) != len(rows):
        raise ValueError("Unexpected count or duplicate target samples")
    print("Body samples with a shoulder reference:", stats["body_reference_available"])
    for name in ("left_wrist", "right_wrist"):
        wrist = sorted((r for r in features if r["landmark_name"] == name),
                       key=lambda r: r["frame_index"])
        last = None
        run = longest = usable = missing = narrow = 0
        for r in wrist:
            i = r["frame_index"]
            left = points.get((i, "left_shoulder"))
            right = points.get((i, "right_shoulder"))
            if left is None or right is None:
                missing += 1
                width = 0
            else:
                width = math.dist((left["x"], left["y"]), (right["x"], right["y"]))
                narrow += int(width < 10)
            valid = width >= 10
            if valid != r["body_reference_available"]:
                raise ValueError(f"Shoulder availability mismatch: {name} frame {i}")
            if valid:
                for axis in ("x", "y"):
                    expected = (2*r[axis] - left[axis] - right[axis]) / (2*width)
                    if not math.isclose(r["normalized_" + axis], expected, abs_tol=1e-8):
                        raise ValueError(f"Coordinate mismatch: {name} frame {i}")
            elif any(r["normalized_" + a] is not None for a in ("x", "y")):
                raise ValueError("Unexpected normalized value without shoulders")
            continuous = valid and last == i-1
            if r["normalized_movement_available"] != continuous:
                raise ValueError(f"Unexpected movement across a gap: {name} frame {i}")
            run = run + 1 if continuous else int(valid)
            longest = max(longest, run)
            last = i if valid else None
            usable += int(valid)
        print(name, "normalized:", usable, "/", len(wrist), "missing shoulders:", missing,
              "too narrow:", narrow, "longest normalized run:", longest)


    return features


def audit_smoothing(features):
    signals, runs, _ = TemporalSmoother(24).smooth(features)
    if len(signals) != len(features):
        raise ValueError("Sample count changed during smoothing")
    for name, expected in (("left_wrist", 4), ("right_wrist", 38)):
        wrist = [r for r in runs if r["landmark_name"] == name]
        longest = max((r["smoothed_samples"] for r in wrist), default=0)
        for run in wrist:
            if run["smoothed_samples"] != max(0, run["input_samples"] - 4):
                raise ValueError("Unexpected centered window support")
        print(name, "smoothed samples:", sum(r["smoothed_samples"] for r in wrist),
              "longest run:", longest, "span (s):", round(max(0, longest-1)/24, 6))
        if longest != expected or any(r["frequency_span_eligible"] for r in wrist):
            raise ValueError(f"Unexpected wrist continuity for {name}")
    candidates, report = RepetitionDetector(24).detect(signals, "S-CONTROLLED-WALKING-001")
    print("Wrist analysis:", report["analysis_status"])
    if candidates or report["analysis_status"] != "insufficient_continuous_observation":
        raise ValueError("Short wrist signals must remain inconclusive")
    print("[PASS] Step 45.4 smoothing and insufficient-observation checks")


def main():
    import cv2
    from src.vision.multi_person_pipeline import MultiPersonPosePipeline

    source = Path("data/test_videos/controlled_walking_01.mp4")
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != "02a2e36b5bfcc191d0faa28e123e0ec675f0052b36cc3caa5b7460ae39461f19":
        raise ValueError("Unexpected replay source")
    pipe = MultiPersonPosePipeline("models/person_detection_mediapipe_2023mar.onnx",
                                   "models/pose_estimation_mediapipe_2023mar.onnx")
    cap = cv2.VideoCapture(str(source))

    def frames():
        for i in range(489):
            ok, image = cap.read()
            if not ok:
                raise ValueError(f"Decode failed at frame {i}")
            _, people, _ = pipe.process_frame(image)
            yield i, i / 24, people
        if cap.read()[0]:
            raise ValueError("Unexpected extra frames")

    try:
        if not cap.isOpened() or abs(cap.get(cv2.CAP_PROP_FPS) - 24) > 0.001:
            raise ValueError("Expected 24 fps")
        rows, segments, timeline, summary = extract_target_trajectory(
            frames(), session_id="S-CONTROLLED-WALKING-001", track_id=2, fps=24)
    finally:
        cap.release()
    print("Track 2:", summary["target_status_counts"])
    print("Retained body samples:", len(rows), "segments:", len(segments))
    for side in ("left_wrist", "right_wrist"):
        runs = [s["sample_count"] for s in segments if s["landmark_name"] == side]
        print(side, "visible frames:", sum(runs), "longest run:", max(runs, default=0))
    if len(timeline) != 489 or summary["target_status_counts"].get("target_observation_available") != 58:
        raise ValueError("Target eligibility differs from Step 44.9")
    if len(rows) != 654 or len(segments) != 87:
        raise ValueError("Trajectory counts differ from Step 45.2")
    features = audit_normalization(rows)
    print("[PASS] Step 45.3 wrist normalization and gap checks")
    audit_smoothing(features)
    print("[PASS] 489 frames, 58 eligible target observations. Wrist visibility reported separately.")


if __name__ == "__main__":
    main()
