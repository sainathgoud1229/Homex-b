"""Aggregate frame-level posture observations into time intervals."""

import math
import pandas as pd


def build_posture_timeline(
    frames: pd.DataFrame,
    fps: float,
) -> pd.DataFrame:
    """Merge consecutive frames with identical posture observations."""

    columns = [
        "session_id",
        "start_frame",
        "end_frame",
        "start_seconds",
        "end_seconds",
        "duration_seconds",
        "hand_raise_status",
        "frame_count",
    ]

    required = {
        "session_id",
        "frame_index",
        "timestamp_seconds",
        "hand_raise_status",
    }

    missing = required - set(frames.columns)

    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    if not math.isfinite(fps) or fps <= 0:
        raise ValueError("FPS must be positive and finite.")

    if frames.empty:
        return pd.DataFrame(columns=columns)

    intervals = []

    for session_id, group in frames.groupby("session_id"):
        group = group.sort_values("frame_index")

        if group["frame_index"].duplicated().any():
            raise ValueError("Duplicate frame indices.")

        current = None

        for row in group.itertuples(index=False):
            index = int(row.frame_index)
            start = float(row.timestamp_seconds)

            if not math.isfinite(start) or start < 0:
                raise ValueError("Invalid frame timestamp.")

            end = start + 1.0 / fps

            status = (
                "unknown"
                if pd.isna(row.hand_raise_status)
                else str(row.hand_raise_status)
            )

            same_interval = (
                current is not None
                and index == current["end_frame"] + 1
                and status == current["hand_raise_status"]
                and abs(start - current["end_seconds"]) <= 0.5 / fps
            )

            if same_interval:
                current["end_frame"] = index
                current["end_seconds"] = end
                current["frame_count"] += 1

            else:
                if current is not None:
                    intervals.append(current)

                current = {
                    "session_id": session_id,
                    "start_frame": index,
                    "end_frame": index,
                    "start_seconds": start,
                    "end_seconds": end,
                    "hand_raise_status": status,
                    "frame_count": 1,
                }

        if current is not None:
            intervals.append(current)

    for interval in intervals:
        interval["duration_seconds"] = round(
            interval["end_seconds"]
            - interval["start_seconds"],
            6,
        )

    return pd.DataFrame(intervals, columns=columns)
