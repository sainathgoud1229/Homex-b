"""Offline wrist replay. Run from homfx with python -m scripts.replay_arm_wrist."""
import argparse
import csv
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile

from src.analytics.trajectory_segmenter import TrajectorySegmenter
from src.analytics.target_trajectory import extract_target_trajectory
from src.analytics.movement_features import MovementFeatureExtractor
from src.analytics.temporal_smoothing import TemporalSmoother
from src.events.repetition_detector import RepetitionDetector

WRISTS = ("left_wrist", "right_wrist")
ELBOWS = ("left_elbow", "right_elbow")
HIPS = ("left_hip", "right_hip")
TORSO = "hip_midpoint"
KEEP = (*WRISTS, "left_shoulder", "right_shoulder")
SESSION = "S-REAL-ARM-001"


def clock(path):
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=avg_frame_rate:frame=best_effort_timestamp_time", "-of", "json", str(path)
    ]))
    fps = float(Fraction(data["streams"][0]["avg_frame_rate"]))
    times = [float(f["best_effort_timestamp_time"]) for f in data["frames"]]
    if not times or fps <= 10:
        raise ValueError("Invalid video clock")
    times = [t-times[0] for t in times]
    if any(not math.isfinite(t) or abs(t-i/fps) > 0.001 for i,t in enumerate(times)):
        raise ValueError("Irregular source timestamps. Review before analysing.")
    return fps, times


def compact(people, *, include_elbows=False, include_torso=False):
    keep = KEEP + ELBOWS if include_elbows else KEEP
    if include_torso:
        keep += HIPS
    result = []
    for p in people:
        if p["track_id"] is None:
            continue
        result.append(dict(track_id=p["track_id"], track_confirmed=p["track_confirmed"],
                           pose_available=p["pose_available"], quality_status=p["quality"]["quality_status"],
                           landmarks=[{k:pt[k] for k in ("landmark_name","observable","x","y")}
                                      for pt in p["landmarks"] if pt["landmark_name"] in keep]))
    return result


def torso_rows(rows, fps):
    """Use only validated same-frame observations from extract_target_trajectory."""
    groups = {}
    for row in rows:
        key = (row["session_id"], row["track_id"], row["frame_index"], row["timestamp_seconds"])
        groups.setdefault(key, {})[row["landmark_name"]] = row
    samples = []
    for points in groups.values():
        if not all(name in points for name in (*HIPS, "left_shoulder", "right_shoulder")):
            continue
        left, right = (points[name] for name in HIPS)
        samples.extend([points["left_shoulder"], points["right_shoulder"]])
        samples.append(dict(left, landmark_name=TORSO,
                            x=(left["x"] + right["x"]) / 2,
                            y=(left["y"] + right["y"]) / 2))
    # Rebuild segments because either hip or shoulder can break continuity.
    segmented, _, _ = TrajectorySegmenter(fps).segment(samples)
    for row in segmented:
        row["segment_id"] = f"{row['session_id']}:{row['segment_id']}"
    return segmented


def analyse_landmarks(history, times, fps, session, landmarks, synthetic=False):
    if not history or len(history) != len(times):
        raise ValueError("Incomplete replay")
    ids = sorted({p["track_id"] for people in history for p in people})
    report = []
    for tid in ids:
        frames = ((i, times[i], people) for i,people in enumerate(history))
        rows, _, _, stats = extract_target_trajectory(
            frames, session_id=session, track_id=tid, fps=fps)
        if landmarks == (TORSO,):
            rows = torso_rows(rows, fps)
        features, _ = MovementFeatureExtractor(fps).extract(rows)
        signals, runs, _ = TemporalSmoother(fps).smooth(features)
        for landmark in landmarks:
            detector = RepetitionDetector(fps, landmarks=(landmark,))
            subset = [r for r in signals if r["landmark_name"] == landmark]
            events, summary = detector.detect(subset, session, is_synthetic_test=synthetic)
            longest = max((r["smoothed_span_seconds"] for r in runs
                           if r["landmark_name"] == landmark), default=0)
            report.append(dict(track_id=tid, landmark=landmark, target_states=stats["target_status_counts"],
                               visible=len(subset), normalized=sum(r["body_reference_available"] for r in subset),
                               smoothed=sum(r["smoothing_available"] for r in subset),
                               longest_seconds=longest, summary=summary, events=events))
    return report


def analyse(history, times, fps, session, synthetic=False):
    """Preserve the Step 45.5 wrist report schema."""
    rows = analyse_landmarks(history, times, fps, session, WRISTS, synthetic)
    for row in rows:
        row["wrist"] = row.pop("landmark")
    return rows


def check_reference(path, digest, fps, frames):
    ref = json.loads(path.read_text())
    if (ref["source_sha256"] != digest or ref["session_id"] != SESSION
            or ref["frames"] != frames or abs(ref["fps"] - fps) > 1e-5):
        raise ValueError("Wrist reference source or clock mismatch")
    return ref["tracks_by_wrist"]


def overlap(a,b,c,d):
    return max(0, min(b,d)-max(a,c)) / (max(b,d)-min(a,c))


def compare(path, report):
    if not path.is_file():
        return None
    comparisons = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["session_id"] != SESSION or row["landmark"] not in WRISTS:
                continue
            a,b = float(row["candidate_start_seconds"]),float(row["candidate_end_seconds"])
            if not 0 <= a < b < math.inf:
                raise ValueError("Invalid historical interval")
            matches = []
            for item in report:
                if item["wrist"] != row["landmark"]:
                    continue
                for e in item["events"]:
                    score = overlap(a,b,e["start_seconds"],e["end_seconds"])
                    if score > 0:
                        matches.append(dict(track_id=item["track_id"],candidate_id=e["candidate_id"],
                                            time_iou=round(score,4)))
            comparisons.append(dict(previous_id=row["candidate_id"], matches=matches))
    return comparisons


def main():
    import cv2
    from src.vision.multi_person_pipeline import MultiPersonPosePipeline
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-elbows", action="store_true")
    parser.add_argument("--reference", type=Path, help="Previous wrist_replay.json")
    parser.add_argument("--torso-reference", type=Path,
                        help="Step 45.6 elbow_replay.json. Enables torso analysis and arm checks.")
    args = parser.parse_args()
    if args.torso_reference and not (args.include_elbows and args.reference):
        parser.error("Torso replay requires --include-elbows and --reference")
    src = Path("data/samples/real_arm_movement_01.mp4")
    fps, times = clock(src)
    if len(times)!=3618 or abs(fps-59.94)>0.01:
        raise ValueError(f"Check the reference recording: {len(times)} frames, {fps} fps")
    with src.open("rb") as f:
        digest = hashlib.file_digest(f,"sha256").hexdigest()
    reference = (check_reference(args.reference, digest, fps, len(times))
                 if args.reference else None)
    print(f"{len(times)} frames at {fps:.5f} fps. Inference width capped at 1280.",flush=True)
    if args.torso_reference:
        previous = json.loads(args.torso_reference.read_text())
        if (previous["source_sha256"] != digest or previous["session_id"] != SESSION
                or previous["frames"] != len(times) or previous["fps"] != fps
                or previous["method"] != "shoulder_relative_elbow_position"):
            raise ValueError("Elbow report source, clock or method mismatch")
    pipe = MultiPersonPosePipeline("models/person_detection_mediapipe_2023mar.onnx",
                                   "models/pose_estimation_mediapipe_2023mar.onnx")
    cap = cv2.VideoCapture(str(src))
    history = []
    try:
        for i in range(len(times)):
            ok, frame = cap.read()
            if not ok:
                raise ValueError(f"Decode failed at frame {i}")
            h,w = frame.shape[:2]
            if w>1280:
                frame = cv2.resize(frame,(1280,round(h*1280/w)),interpolation=cv2.INTER_AREA)
            _,people,_ = pipe.process_frame(frame)
            history.append(compact(people, include_elbows=args.include_elbows,
                                   include_torso=bool(args.torso_reference)))
            if (i+1)%300==0:
                print("Decoded",i+1,flush=True)
        if cap.read()[0]:
            raise ValueError("Unexpected extra frames")
    finally:
        cap.release()
    report = analyse(history,times,fps,SESSION)
    if not report:
        raise ValueError("No tracks available. Wrist movement cannot be assessed.")
    for r in report:
        print(r["track_id"],r["wrist"],"visible/normalized/smoothed:",
              r["visible"],r["normalized"],r["smoothed"],"longest seconds:",r["longest_seconds"],
              r["summary"]["analysis_status"],"candidates:",len(r["events"]))
        for e in r["events"]:
            print(" ",e["start_seconds"],e["end_seconds"],"Hz:",e["frequency_hz"],
                  "cycles:",e["cycle_count"],"review:",e["review_status"])
    folder=Path(tempfile.mkdtemp(prefix="scarb45-",dir=Path.home()))
    output=folder/"wrist_replay.json"
    data=dict(session_id=SESSION,source_sha256=digest,frames=len(times),fps=fps,
              identity_verified=False,tracks_by_wrist=report)
    output.write_text(json.dumps(data,indent=2,allow_nan=False))
    print("Local report:",output)
    if reference is not None:
        if json.loads(json.dumps(report)) != reference:
            raise ValueError("Wrist results changed. Compare saved report before interpreting elbows.")
        print("[PASS] Wrist results match the reference report.")
    if args.include_elbows:
        elbows = analyse_landmarks(history, times, fps, SESSION, ELBOWS)
        destination = folder / "elbow_replay.json"
        destination.write_text(json.dumps(dict(
            session_id=SESSION, source_sha256=digest, frames=len(times), fps=fps,
            identity_verified=False, method="shoulder_relative_elbow_position",
            tracks_by_elbow=elbows), indent=2, allow_nan=False))
        print("Elbow report:", destination)
        for r in elbows:
            print("ID", r["track_id"], r["landmark"], "visible/normalized/smoothed:",
                  r["visible"], r["normalized"], r["smoothed"], "longest seconds:",
                  r["longest_seconds"], r["summary"]["analysis_status"],
                  "candidates:", len(r["events"]))
            if r["summary"]["eligible_signal_runs"]:
                print("  Rejections:", r["summary"]["evidence_rejection_reasons"])
            for e in r["events"]:
                print(" ", e["start_seconds"], e["end_seconds"], e["frequency_hz"],
                      "Hz", e["cycle_count"], "cycles", e["review_status"])
    if args.torso_reference:
        if json.loads(json.dumps(elbows)) != previous["tracks_by_elbow"]:
            raise ValueError("Elbow results changed. Review saved reports before continuing.")
        print("[PASS] Elbow results match the reference report.")
        torso = analyse_landmarks(history, times, fps, SESSION, (TORSO,))
        destination = folder / "torso_replay.json"
        destination.write_text(json.dumps(dict(
            session_id=SESSION, source_sha256=digest, frames=len(times), fps=fps,
            identity_verified=False, review_required=True,
            method="2d_hip_midpoint_relative_to_shoulder_midpoint_in_shoulder_widths",
            tracks=torso), indent=2, allow_nan=False))
        print("Torso report:", destination)
        for r in torso:
            summary = r["summary"]
            print("ID", r["track_id"], "four points/normalized/smoothed:",
                  r["visible"], r["normalized"], r["smoothed"], "longest seconds:",
                  r["longest_seconds"], summary["analysis_status"], "candidates:", len(r["events"]))
            if summary["eligible_signal_runs"]:
                print("  Rejections:", summary["evidence_rejection_reasons"])
            for event in r["events"]:
                print(" ", event["start_seconds"], event["end_seconds"],
                      event["frequency_hz"], "Hz", event["cycle_count"], "cycles, review pending")
    old=compare(Path("outputs/events/real_video_human_review.csv"),report)
    if old:
        (folder/"interval_overlap.json").write_text(json.dumps(old,indent=2))
        print("Prior rows with same-wrist time overlap:",sum(bool(r["matches"]) for r in old),
              "of",len(old),"(identity and source equivalence unverified)")
    else:
        print("No matching prior review rows. Skipped comparison.")


if __name__=="__main__":
    main()
