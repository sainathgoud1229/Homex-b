"""Observation-aware temporal smoothing for recorded trajectories."""

from collections import defaultdict
from statistics import median
import math


class TemporalSmoother:
    """Smooth coordinates without crossing observation gaps."""

    def __init__(
        self,
        fps,
        window_size=5,
        minimum_frequency_span=3.0,
        adaptive_edges=False,
    ):

        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("Invalid FPS.")

        if window_size < 3 or window_size % 2 == 0:
            raise ValueError("Window size must be odd and >= 3.")

        if (
            not math.isfinite(minimum_frequency_span)
            or minimum_frequency_span <= 0
        ):
            raise ValueError("Invalid frequency analysis span.")

        self.fps = fps
        self.window_size = window_size
        self.half_window = window_size // 2
        self.max_time_gap = 1.5 / fps
        self.minimum_frequency_span = minimum_frequency_span
        self.adaptive_edges = bool(adaptive_edges)

    @staticmethod
    def is_true(value):
        return str(value).strip().lower() in {"true", "1"}

    @staticmethod
    def finite(value):

        try:
            return math.isfinite(float(value))

        except (TypeError, ValueError):
            return False

    def smooth(self, records):

        groups = defaultdict(list)
        seen = set()
        sessions = set()

        for record in records:

            row = dict(record)
            session = row.get("session_id")
            if "session_id" in row and (session is None or not str(session).strip()):
                raise ValueError("Empty session ID")
            sessions.add(str(session) if session is not None else None)
            if len(sessions) > 1:
                raise ValueError("Mixed sessions in temporal smoothing")

            row["frame_index"] = int(row["frame_index"])
            row["track_id"] = int(row["track_id"])
            row["timestamp_seconds"] = float(
                row["timestamp_seconds"]
            )

            if not math.isfinite(row["timestamp_seconds"]):
                raise ValueError("Invalid timestamp.")

            key = (
                row["track_id"],
                row["landmark_name"],
                row["frame_index"],
            )

            if key in seen:
                raise ValueError(f"Duplicate observation: {key}")

            seen.add(key)

            row.update({
                "smoothing_run_id": None,
                "smoothed_normalized_x": None,
                "smoothed_normalized_y": None,
                "smoothed_normalized_speed_per_second": None,
                "smoothing_available": False,
                "smoothed_movement_available": False,
            })

            groups[row["segment_id"]].append(row)

        output = []
        run_summaries = []

        for segment_id, rows in sorted(groups.items()):

            rows.sort(key=lambda r: r["frame_index"])

            if len({
                r["track_id"] for r in rows
            }) != 1:
                raise ValueError("Mixed track IDs.")

            if len({
                r["landmark_name"] for r in rows
            }) != 1:
                raise ValueError("Mixed landmark names.")

            runs = []
            current = []

            for row in rows:

                valid = (
                    self.is_true(row["body_reference_available"])
                    and self.finite(row["normalized_x"])
                    and self.finite(row["normalized_y"])
                )

                if not valid:

                    if current:
                        runs.append(current)
                        current = []

                    continue

                if current:

                    previous = current[-1]

                    frame_gap = (
                        row["frame_index"]
                        - previous["frame_index"]
                    )

                    time_gap = (
                        row["timestamp_seconds"]
                        - previous["timestamp_seconds"]
                    )

                    if not (
                        frame_gap == 1
                        and 0 < time_gap <= self.max_time_gap
                    ):

                        runs.append(current)
                        current = []

                current.append(row)

            if current:
                runs.append(current)

            for number, run in enumerate(runs, start=1):

                run_id = f"{segment_id}-R{number:03d}"

                for row in run:
                    row["smoothing_run_id"] = run_id

                # Require a complete centered smoothing window.

                for i in range(1, len(run) - 1):

                    half_window = min(
                        self.half_window,
                        i,
                        len(run) - i - 1,
                    )

                    if (
                        not self.adaptive_edges
                        and half_window < self.half_window
                    ):
                        continue

                    window = run[
                        i - half_window:
                        i + half_window + 1
                    ]

                    run[i]["smoothed_normalized_x"] = median(
                        float(r["normalized_x"])
                        for r in window
                    )

                    run[i]["smoothed_normalized_y"] = median(
                        float(r["normalized_y"])
                        for r in window
                    )

                    run[i]["smoothing_available"] = True

                # Derive speed from smoothed positions.

                for previous, current_row in zip(
                    run, run[1:]
                ):

                    if not (
                        previous["smoothing_available"]
                        and current_row["smoothing_available"]
                    ):
                        continue

                    dt = (
                        current_row["timestamp_seconds"]
                        - previous["timestamp_seconds"]
                    )

                    dx = (
                        current_row["smoothed_normalized_x"]
                        - previous["smoothed_normalized_x"]
                    )

                    dy = (
                        current_row["smoothed_normalized_y"]
                        - previous["smoothed_normalized_y"]
                    )

                    current_row[
                        "smoothed_normalized_speed_per_second"
                    ] = math.hypot(dx, dy) / dt

                    current_row[
                        "smoothed_movement_available"
                    ] = True

                usable = [
                    r for r in run
                    if r["smoothing_available"]
                ]

                span = (
                    usable[-1]["timestamp_seconds"]
                    - usable[0]["timestamp_seconds"]
                    if len(usable) >= 2 else 0.0
                )

                run_summaries.append({
                    "run_id": run_id,
                    "segment_id": segment_id,
                    "track_id": run[0]["track_id"],
                    "landmark_name": run[0]["landmark_name"],
                    "input_samples": len(run),
                    "smoothed_samples": len(usable),
                    "smoothed_span_seconds": round(span, 6),
                    "frequency_span_eligible": (
                        span >= self.minimum_frequency_span
                    ),
                })

            output.extend(rows)

        summary = {
            "input_records": len(seen),
            "output_records": len(output),
            "input_segments": len(groups),
            "continuous_reference_runs": len(run_summaries),
            "smoothed_coordinate_records": sum(
                r["smoothing_available"] for r in output
            ),
            "smoothed_speed_records": sum(
                r["smoothed_movement_available"]
                for r in output
            ),
            "frequency_span_eligible_runs": sum(
                r["frequency_span_eligible"]
                for r in run_summaries
            ),
            "longest_smoothed_span_seconds": max(
                (
                    r["smoothed_span_seconds"]
                    for r in run_summaries
                ),
                default=0,
            ),
            "source_fps": self.fps,
            "window_size": self.window_size,
            "minimum_frequency_span_seconds": (
                self.minimum_frequency_span
            ),
            "adaptive_edges": self.adaptive_edges,
            "method": (
                "adaptive_centered_median_filter_v1"
                if self.adaptive_edges
                else "centered_median_filter_v1"
            ),
        }

        return output, run_summaries, summary
