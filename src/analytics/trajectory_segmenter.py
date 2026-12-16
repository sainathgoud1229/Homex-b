"""Build continuous, observation-aware landmark trajectories."""

from collections import Counter, defaultdict
import math


class TrajectorySegmenter:
    """Separate landmark observations into continuous segments."""

    REQUIRED_FIELDS = {
        "frame_index",
        "timestamp_seconds",
        "track_id",
        "track_confirmed",
        "quality_status",
        "landmark_name",
        "observable",
        "x",
        "y",
    }

    def __init__(self, fps, max_gap_factor=1.5):

        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("Invalid source FPS.")

        if not math.isfinite(max_gap_factor) or max_gap_factor < 1:
            raise ValueError("Invalid gap factor.")

        self.fps = fps
        self.max_time_gap = max_gap_factor / fps

    @staticmethod
    def _is_true(value):
        return str(value).strip().lower() in {
            "true", "1"
        }

    @staticmethod
    def _finite(value):

        try:
            return math.isfinite(float(value))
        except (TypeError, ValueError):
            return False

    def segment(self, records):

        groups = defaultdict(list)
        excluded = Counter()
        seen = set()

        total_records = 0

        for record in records:

            total_records += 1

            missing = self.REQUIRED_FIELDS - record.keys()

            if missing:
                raise ValueError(
                    f"Missing fields: {sorted(missing)}"
                )

            frame = int(record["frame_index"])
            track_id = int(record["track_id"])
            name = record["landmark_name"]

            if frame < 0 or track_id < 1:
                raise ValueError("Invalid frame or track ID.")

            key = (track_id, name, frame)

            if key in seen:
                raise ValueError(
                    f"Duplicate landmark observation: {key}"
                )

            seen.add(key)

            if not self._is_true(record["track_confirmed"]):
                excluded["unconfirmed_track"] += 1
                continue

            if record["quality_status"] not in {
                "valid", "partial"
            }:
                excluded["pose_quality_warning_or_unavailable"] += 1
                continue

            if not self._is_true(record["observable"]):
                excluded["landmark_unobservable"] += 1
                continue

            if not all(
                self._finite(record[field])
                for field in [
                    "x", "y", "timestamp_seconds"
                ]
            ):
                excluded["invalid_coordinates_or_timestamp"] += 1
                continue

            timestamp = float(record["timestamp_seconds"])

            if timestamp < 0:
                excluded["invalid_coordinates_or_timestamp"] += 1
                continue

            row = dict(record)

            row["frame_index"] = frame
            row["track_id"] = track_id
            row["timestamp_seconds"] = timestamp
            row["x"] = float(record["x"])
            row["y"] = float(record["y"])

            groups[(track_id, name)].append(row)

        segments = []
        segmented_records = []

        def save_segment(track_id, name, number, rows):

            segment_id = (
                f"T{track_id:03d}-{name}-S{number:04d}"
            )

            first = rows[0]
            last = rows[-1]

            segments.append({
                "segment_id": segment_id,
                "track_id": track_id,
                "landmark_name": name,
                "start_frame": first["frame_index"],
                "end_frame": last["frame_index"],
                "start_seconds": first["timestamp_seconds"],
                "end_seconds": last["timestamp_seconds"],
                "sample_count": len(rows),
                "timestamp_span_seconds": round(
                    last["timestamp_seconds"]
                    - first["timestamp_seconds"],
                    6,
                ),
            })

            for row in rows:

                segmented_records.append({
                    **row,
                    "segment_id": segment_id,
                })

        for (track_id, name), rows in sorted(groups.items()):

            rows.sort(
                key=lambda row: row["frame_index"]
            )

            current = []
            segment_number = 1

            for row in rows:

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

                    continuous = (
                        frame_gap == 1
                        and 0 < time_gap <= self.max_time_gap
                    )

                    if not continuous:

                        save_segment(
                            track_id,
                            name,
                            segment_number,
                            current,
                        )

                        segment_number += 1
                        current = []

                current.append(row)

            if current:

                save_segment(
                    track_id,
                    name,
                    segment_number,
                    current,
                )

        summary = {
            "total_input_records": total_records,
            "retained_records": len(segmented_records),
            "excluded_records": sum(excluded.values()),
            "exclusion_reasons": dict(excluded),
            "total_segments": len(segments),
            "single_sample_segments": sum(
                segment["sample_count"] == 1
                for segment in segments
            ),
            "longest_segment_samples": max(
                (
                    segment["sample_count"]
                    for segment in segments
                ),
                default=0,
            ),
            "source_fps": self.fps,
            "method": "observation_aware_segmentation_v1",
        }

        assert (
            summary["retained_records"]
            + summary["excluded_records"]
            == total_records
        )

        return segmented_records, segments, summary
