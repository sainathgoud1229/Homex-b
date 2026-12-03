
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

FRAME_FILE = (
    ROOT / "outputs/reports/real_arm_movement_01_frame_summary.csv"
)

LANDMARK_FILE = (
    ROOT / "outputs/reports/real_arm_movement_01_landmarks.csv"
)

CANDIDATE_FILE = (
    ROOT / "outputs/events/real_video_event_validation.csv"
)

WRIST_OUTPUT = (
    ROOT / "outputs/reports/real_video_wrist_observability_timeline.csv"
)

MOVEMENT_OUTPUT = (
    ROOT / "outputs/events/real_video_movement_timeline.csv"
)

WRISTS = ["left_wrist", "right_wrist"]
SHOULDERS = ["left_shoulder", "right_shoulder"]


def load_inputs():
    for path in [FRAME_FILE, LANDMARK_FILE, CANDIDATE_FILE]:
        if not path.exists():
            raise FileNotFoundError(f"Missing file: {path}")

    frames = pd.read_csv(FRAME_FILE)
    landmarks = pd.read_csv(LANDMARK_FILE)
    candidates = pd.read_csv(CANDIDATE_FILE)

    return frames, landmarks, candidates


def to_bool(value):
    if pd.isna(value):
        return False

    return str(value).strip().lower() in ("true", "1", "yes")


def build_wrist_timeline(frames, landmarks):
    records = []

    for wrist in WRISTS:
        required = [wrist] + SHOULDERS

        selected = landmarks[
            landmarks["landmark_name"].isin(required)
        ].copy()

        selected["observable_bool"] = (
            selected["observable"].apply(to_bool)
        )

        pivot = selected.pivot(
            index="frame_index",
            columns="landmark_name",
            values="observable_bool",
        )

        missing = set(required) - set(pivot.columns)

        if missing:
            raise ValueError(
                f"Missing landmarks for {wrist}: {sorted(missing)}"
            )

        pivot = pivot.reindex(frames["frame_index"])

        # Wrist analysis requires the target wrist and both shoulders.
        valid = pivot[required].fillna(False).all(axis=1)

        for position, (_, frame) in enumerate(frames.iterrows()):
            records.append({
                "session_id": frame["session_id"],
                "frame_index": int(frame["frame_index"]),
                "timestamp_seconds": float(
                    frame["timestamp_seconds"]
                ),
                "landmark": wrist,
                "analysis_available": bool(valid.iloc[position]),
                "availability_status": (
                    "analysable"
                    if valid.iloc[position]
                    else "unavailable"
                ),
            })

    timeline = pd.DataFrame(records)

    return timeline


def compress_intervals(timeline, frame_interval):
    results = []

    for landmark, group in timeline.groupby("landmark"):
        group = group.sort_values("frame_index").reset_index(drop=True)

        start_index = 0

        for index in range(1, len(group) + 1):
            same_status = (
                index < len(group)
                and group.loc[index, "availability_status"]
                == group.loc[start_index, "availability_status"]
                and group.loc[index, "frame_index"]
                == group.loc[index - 1, "frame_index"] + 1
            )

            if same_status:
                continue

            first = group.loc[start_index]
            last = group.loc[index - 1]

            start_time = float(first["timestamp_seconds"])
            end_time = (
                float(last["timestamp_seconds"]) + frame_interval
            )

            results.append({
                "landmark": landmark,
                "start_frame": int(first["frame_index"]),
                "end_frame": int(last["frame_index"]),
                "start_seconds": round(start_time, 3),
                "end_seconds": round(end_time, 3),
                "duration_seconds": round(
                    end_time - start_time, 3
                ),
                "availability_status": first["availability_status"],
                "frame_count": index - start_index,
            })

            start_index = index

    return pd.DataFrame(results)


def build_movement_timeline(candidates):
    output = candidates.copy()

    output["timeline_type"] = "movement_candidate"
    output["timeline_start_seconds"] = output["start_seconds"]
    output["timeline_end_seconds"] = output["end_seconds"]

    output["display_label"] = (
        output["candidate_id"].astype(str)
        + " - "
        + output["landmark"].astype(str)
    )

    output["confirmation_status"] = output[
        "validation_status"
    ]

    columns = [
        "session_id",
        "candidate_id",
        "landmark",
        "timeline_type",
        "timeline_start_seconds",
        "timeline_end_seconds",
        "duration_seconds",
        "display_label",
        "confirmation_status",
        "tracking_warning",
        "review_decision",
        "is_confirmed_event",
    ]

    return output[columns]


def main():
    frames, landmarks, candidates = load_inputs()

    session_ids = frames["session_id"].dropna().unique()

    if len(session_ids) != 1:
        raise ValueError("Expected exactly one video session.")

    if not (
        landmarks["session_id"].dropna().unique()[0]
        == session_ids[0]
    ):
        raise ValueError("Frame and landmark sessions do not match.")

    if not (
        candidates["session_id"].dropna().unique()[0]
        == session_ids[0]
    ):
        raise ValueError("Candidate and video sessions do not match.")

    timestamps = frames["timestamp_seconds"].astype(float)
    frame_interval = timestamps.diff().dropna().median()

    if pd.isna(frame_interval) or frame_interval <= 0:
        raise ValueError("Invalid video frame interval.")

    frame_interval = float(frame_interval)

    wrist_frames = build_wrist_timeline(
        frames,
        landmarks,
    )

    wrist_intervals = compress_intervals(
        wrist_frames,
        frame_interval,
    )

    movement_timeline = build_movement_timeline(
        candidates,
    )

    WRIST_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    MOVEMENT_OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    wrist_intervals.to_csv(WRIST_OUTPUT, index=False)
    movement_timeline.to_csv(MOVEMENT_OUTPUT, index=False)

    print("\n" + "=" * 60)
    print("REAL VIDEO MOVEMENT TIMELINE GENERATED")
    print("=" * 60)

    print("\nWRIST OBSERVABILITY:")
    print(
        wrist_frames.groupby(
            ["landmark", "availability_status"]
        ).size().to_string()
    )

    print("\nOBSERVABILITY INTERVALS:")
    print(len(wrist_intervals))

    print("\nMOVEMENT CANDIDATES:")
    print(len(movement_timeline))

    print("\nGENERATED FILES:")
    print(WRIST_OUTPUT)
    print(MOVEMENT_OUTPUT)


if __name__ == "__main__":
    main()

