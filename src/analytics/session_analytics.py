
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

OUTPUT_DIR = ROOT / "outputs/reports"

SESSION_OUTPUT = OUTPUT_DIR / "real_video_session_analytics.csv"
REGION_OUTPUT = OUTPUT_DIR / "real_video_region_analytics.csv"
TEXT_OUTPUT = OUTPUT_DIR / "real_video_session_summary.txt"


# MediaPipe Pose landmark groups.
# These groups are mutually exclusive to avoid double counting.
REGIONS = {
    "head_face": [
        "nose",
        "left_eye_inner",
        "left_eye",
        "left_eye_outer",
        "right_eye_inner",
        "right_eye",
        "right_eye_outer",
        "left_ear",
        "right_ear",
        "mouth_left",
        "mouth_right",
    ],
    "upper_limbs": [
        "left_shoulder",
        "right_shoulder",
        "left_elbow",
        "right_elbow",
        "left_wrist",
        "right_wrist",
        "left_pinky",
        "right_pinky",
        "left_index",
        "right_index",
        "left_thumb",
        "right_thumb",
    ],
    "torso": [
        "left_hip",
        "right_hip",
    ],
    "lower_limbs": [
        "left_knee",
        "right_knee",
        "left_ankle",
        "right_ankle",
        "left_heel",
        "right_heel",
        "left_foot_index",
        "right_foot_index",
    ],
}


def parse_bool(series):
    """Convert CSV boolean values safely."""
    return (
        series.astype(str)
        .str.strip()
        .str.lower()
        .isin(["true", "1", "yes"])
    )


def load_inputs():
    for path in [FRAME_FILE, LANDMARK_FILE, CANDIDATE_FILE]:
        if not path.exists():
            raise FileNotFoundError(f"Required file not found: {path}")

    frames = pd.read_csv(FRAME_FILE)
    landmarks = pd.read_csv(LANDMARK_FILE)
    candidates = pd.read_csv(CANDIDATE_FILE)

    return frames, landmarks, candidates


def validate_inputs(frames, landmarks, candidates):
    required_frame_columns = [
        "session_id",
        "frame_index",
        "timestamp_seconds",
        "person_detected",
        "observable_landmark_count",
        "observability_status",
    ]

    required_landmark_columns = [
        "session_id",
        "frame_index",
        "timestamp_seconds",
        "landmark_name",
        "observable",
    ]

    required_candidate_columns = [
        "candidate_id",
        "landmark",
        "duration_seconds",
        "tracking_warning",
        "review_decision",
        "validation_status",
        "is_confirmed_event",
    ]

    for column in required_frame_columns:
        if column not in frames.columns:
            raise ValueError(f"Frame CSV missing column: {column}")

    for column in required_landmark_columns:
        if column not in landmarks.columns:
            raise ValueError(f"Landmark CSV missing column: {column}")

    for column in required_candidate_columns:
        if column not in candidates.columns:
            raise ValueError(f"Candidate CSV missing column: {column}")

    if frames.empty or landmarks.empty:
        raise ValueError("Frame or landmark data is empty.")

    if frames["frame_index"].duplicated().any():
        raise ValueError("Duplicate frame indexes found.")

    if landmarks.duplicated(
        subset=["frame_index", "landmark_name"]
    ).any():
        raise ValueError("Duplicate frame/landmark records found.")

    frame_session_ids = frames["session_id"].dropna().unique()
    landmark_session_ids = landmarks["session_id"].dropna().unique()

    if len(frame_session_ids) != 1 or len(landmark_session_ids) != 1:
        raise ValueError("Expected exactly one session in real-video inputs.")

    if frame_session_ids[0] != landmark_session_ids[0]:
        raise ValueError("Frame and landmark session IDs do not match.")

    if candidates["session_id"].nunique() != 1:
        raise ValueError("Candidate data contains multiple sessions.")

    if candidates["session_id"].iloc[0] != frame_session_ids[0]:
        raise ValueError("Candidate session does not match video session.")

    if not frames["timestamp_seconds"].is_monotonic_increasing:
        raise ValueError("Frame timestamps are not in chronological order.")

    if (frames["timestamp_seconds"].diff().dropna() <= 0).any():
        raise ValueError("Frame timestamps must be strictly increasing.")

    unknown_landmarks = (
        set(landmarks["landmark_name"].dropna().unique())
        - set(name for names in REGIONS.values() for name in names)
    )

    if unknown_landmarks:
        raise ValueError(
            f"Unmapped landmark names found: {sorted(unknown_landmarks)}"
        )


def calculate_frame_durations(frames):
    """Estimate each frame's represented time interval."""
    timestamps = frames["timestamp_seconds"].astype(float)

    intervals = timestamps.shift(-1) - timestamps
    median_interval = intervals.dropna().median()

    if pd.isna(median_interval) or median_interval <= 0:
        raise ValueError("Could not calculate a valid frame interval.")

    intervals.iloc[-1] = median_interval

    if (intervals <= 0).any():
        raise ValueError("Invalid frame duration detected.")

    return intervals


def calculate_region_analytics(frames, landmarks, frame_durations):
    results = []

    landmarks = landmarks.copy()
    landmarks["observable_bool"] = parse_bool(landmarks["observable"])

    for region_name, region_landmarks in REGIONS.items():
        region_data = landmarks[
            landmarks["landmark_name"].isin(region_landmarks)
        ].copy()

        expected_count = len(region_landmarks)

        if region_data["landmark_name"].nunique() != expected_count:
            raise ValueError(
                f"Missing landmarks for region: {region_name}"
            )

        observed_counts = (
            region_data.groupby("frame_index")["observable_bool"]
            .sum()
            .rename("observable_landmarks")
        )

        region_frames = frames[
            ["frame_index", "timestamp_seconds"]
        ].copy()

        region_frames = region_frames.merge(
            observed_counts,
            on="frame_index",
            how="left",
            validate="one_to_one",
        )

        region_frames["observable_landmarks"] = (
            region_frames["observable_landmarks"]
            .fillna(0)
            .astype(int)
        )

        region_frames["unavailable_landmarks"] = (
            expected_count - region_frames["observable_landmarks"]
        )

        region_frames["frame_duration_seconds"] = frame_durations.values

        region_frames["region_status"] = "not_observable"

        region_frames.loc[
            region_frames["observable_landmarks"] == expected_count,
            "region_status",
        ] = "fully_observable"

        region_frames.loc[
            (region_frames["observable_landmarks"] > 0)
            & (region_frames["observable_landmarks"] < expected_count),
            "region_status",
        ] = "partially_observable"

        fully = region_frames["region_status"] == "fully_observable"
        partial = region_frames["region_status"] == "partially_observable"
        unavailable = region_frames["region_status"] == "not_observable"

        total_observations = len(region_frames) * expected_count
        observable_observations = int(
            region_frames["observable_landmarks"].sum()
        )

        analysable_duration = region_frames.loc[
            fully | partial, "frame_duration_seconds"
        ].sum()

        fully_observable_duration = region_frames.loc[
            fully, "frame_duration_seconds"
        ].sum()

        unavailable_duration = region_frames.loc[
            unavailable, "frame_duration_seconds"
        ].sum()

        results.append({
            "body_region": region_name,
            "landmark_count": expected_count,
            "total_frames": len(region_frames),
            "fully_observable_frames": int(fully.sum()),
            "partially_observable_frames": int(partial.sum()),
            "not_observable_frames": int(unavailable.sum()),
            "total_landmark_observations": total_observations,
            "observable_landmark_observations": observable_observations,
            "unavailable_landmark_observations": (
                total_observations - observable_observations
            ),
            "observability_percentage": round(
                observable_observations / total_observations * 100, 2
            ),
            "analysable_duration_seconds": round(
                analysable_duration, 3
            ),
            "fully_observable_duration_seconds": round(
                fully_observable_duration, 3
            ),
            "not_observable_duration_seconds": round(
                unavailable_duration, 3
            ),
        })

    return pd.DataFrame(results)


def calculate_session_analytics(frames, landmarks, candidates, frame_durations):
    frames = frames.copy()

    frames["person_detected_bool"] = parse_bool(
        frames["person_detected"]
    )

    frames["observable_landmark_count"] = (
        pd.to_numeric(
            frames["observable_landmark_count"],
            errors="coerce",
        )
        .fillna(0)
    )

    frames["frame_duration_seconds"] = frame_durations.values

    total_duration = frames["frame_duration_seconds"].sum()

    analysable = (
        frames["person_detected_bool"]
        & (frames["observable_landmark_count"] > 0)
    )

    fully_observable = (
        frames["observability_status"]
        .astype(str)
        .str.strip()
        .str.lower()
        .eq("observable")
    )

    partially_observable = (
        frames["observability_status"]
        .astype(str)
        .str.strip()
        .str.lower()
        .eq("partial")
    )

    unavailable = ~analysable

    observable_landmark_observations = int(
        parse_bool(landmarks["observable"]).sum()
    )

    total_landmark_observations = len(landmarks)

    candidate_count = len(candidates)

    confirmed_count = int(
        parse_bool(candidates["is_confirmed_event"]).sum()
    )

    warning_count = sum(
        1 for value in candidates["tracking_warning"]
        if str(value).strip().lower() not in ("", "nan", "none")
    )

    pending_count = sum(
        1 for value in candidates["review_decision"]
        if str(value).strip().lower() in ("", "nan", "pending")
    )

    candidate_durations = pd.to_numeric(
        candidates["duration_seconds"],
        errors="coerce",
    )

    summary = {
        "session_id": frames["session_id"].iloc[0],
        "data_source": "real_video",
        "total_frames": len(frames),
        "total_landmark_records": len(landmarks),
        "video_duration_seconds": round(total_duration, 3),
        "estimated_fps": round(1 / frame_durations.median(), 2),
        "observable_frames": int(fully_observable.sum()),
        "partially_observable_frames": int(partially_observable.sum()),
        "analysable_frames": int(analysable.sum()),
        "unavailable_frames": int(unavailable.sum()),
        "analysable_duration_seconds": round(
            frames.loc[analysable, "frame_duration_seconds"].sum(), 3
        ),
        "unavailable_duration_seconds": round(
            frames.loc[unavailable, "frame_duration_seconds"].sum(), 3
        ),
        "frame_analysability_percentage": round(
            analysable.sum() / len(frames) * 100, 2
        ),
        "observable_landmark_observations": observable_landmark_observations,
        "unavailable_landmark_observations": (
            total_landmark_observations - observable_landmark_observations
        ),
        "landmark_observability_percentage": round(
            observable_landmark_observations
            / total_landmark_observations * 100,
            2,
        ),
        "candidate_count": candidate_count,
        "confirmed_event_count": confirmed_count,
        "pending_review_count": pending_count,
        "tracking_warning_count": warning_count,
        "candidate_duration_sum_seconds": round(
            candidate_durations.sum(), 3
        ),
        "clinical_interpretation": "not_performed",
    }

    return pd.DataFrame([summary])


def write_text_report(session, regions, candidates):
    row = session.iloc[0]

    lines = [
        "SAACHIVYA MEDICAL - REAL VIDEO SESSION SUMMARY",
        "=" * 55,
        "",
        f"Session ID: {row['session_id']}",
        f"Data source: {row['data_source']}",
        f"Video duration: {row['video_duration_seconds']} seconds",
        f"Total frames: {row['total_frames']}",
        f"Estimated FPS: {row['estimated_fps']}",
        "",
        "FRAME OBSERVABILITY",
        "-" * 55,
        f"Fully observable frames: {row['observable_frames']}",
        f"Partially observable frames: {row['partially_observable_frames']}",
        f"Analysable frames: {row['analysable_frames']}",
        f"Unavailable frames: {row['unavailable_frames']}",
        f"Analysable duration: {row['analysable_duration_seconds']} seconds",
        f"Unavailable duration: {row['unavailable_duration_seconds']} seconds",
        f"Frame analysability: {row['frame_analysability_percentage']}%",
        "",
        "LANDMARK OBSERVABILITY",
        "-" * 55,
        f"Total landmark records: {row['total_landmark_records']}",
        f"Observable records: {row['observable_landmark_observations']}",
        f"Unavailable records: {row['unavailable_landmark_observations']}",
        f"Landmark observability: {row['landmark_observability_percentage']}%",
        "",
        "BODY REGION ANALYTICS",
        "-" * 55,
    ]

    for _, region in regions.iterrows():
        lines.extend([
            f"{region['body_region']}:",
            f"  Observability: {region['observability_percentage']}%",
            f"  Analysable duration: {region['analysable_duration_seconds']} seconds",
            f"  Fully observable frames: {region['fully_observable_frames']}",
            f"  Partially observable frames: {region['partially_observable_frames']}",
            f"  Not observable frames: {region['not_observable_frames']}",
        ])

    lines.extend([
        "",
        "MOVEMENT CANDIDATE REVIEW",
        "-" * 55,
        f"Candidates detected: {row['candidate_count']}",
        f"Confirmed events: {row['confirmed_event_count']}",
        f"Pending reviews: {row['pending_review_count']}",
        f"Candidates with tracking warnings: {row['tracking_warning_count']}",
        "",
        "Candidate details:",
    ])

    for _, candidate in candidates.iterrows():
        lines.append(
            f"  {candidate['candidate_id']} | "
            f"{candidate['landmark']} | "
            f"{candidate['start_seconds']:.3f}-"
            f"{candidate['end_seconds']:.3f}s | "
            f"{candidate['validation_status']}"
        )

    lines.extend([
        "",
        "IMPORTANT:",
        "Algorithmic candidates are not confirmed movement events.",
        "Human review is required before confirmation.",
        "This report does not provide clinical interpretation or diagnosis.",
    ])

    TEXT_OUTPUT.write_text("\n".join(lines), encoding="utf-8")


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    frames, landmarks, candidates = load_inputs()

    validate_inputs(frames, landmarks, candidates)

    frame_durations = calculate_frame_durations(frames)

    regions = calculate_region_analytics(
        frames,
        landmarks,
        frame_durations,
    )

    session = calculate_session_analytics(
        frames,
        landmarks,
        candidates,
        frame_durations,
    )

    session.to_csv(SESSION_OUTPUT, index=False)
    regions.to_csv(REGION_OUTPUT, index=False)

    write_text_report(session, regions, candidates)

    print("\n" + "=" * 60)
    print("REAL VIDEO SESSION ANALYTICS COMPLETED")
    print("=" * 60)

    print("\nSESSION SUMMARY:")
    print(session.T.to_string(header=False))

    print("\nBODY REGION ANALYTICS:")
    print(regions.to_string(index=False))

    print("\nGENERATED FILES:")
    print(SESSION_OUTPUT)
    print(REGION_OUTPUT)
    print(TEXT_OUTPUT)


if __name__ == "__main__":
    main()
