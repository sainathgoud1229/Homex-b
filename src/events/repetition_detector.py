"""Generate reviewable repetitive movement candidates."""

from collections import Counter, defaultdict
from uuid import uuid5, NAMESPACE_URL
import math

from src.analytics.frequency_estimator import FrequencyEstimator


class RepetitionDetector:
    """Detect periodic movement within continuous person trajectories."""

    EVENT_FIELDS = [
        "candidate_id",
        "session_id",
        "track_id",
        "landmark",
        "signal_axis",
        "smoothing_run_id",
        "start_frame",
        "end_frame",
        "start_seconds",
        "end_seconds",
        "duration_seconds",
        "frequency_hz",
        "dominant_frequency_hz",
        "cycle_count",
        "recurrence_cv",
        "amplitude",
        "mean_cycle_amplitude",
        "observable_samples",
        "expected_samples",
        "observability_percentage",
        "confidence",
        "confidence_method",
        "candidate_detected",
        "candidate_status",
        "tracking_warning",
        "review_required",
        "review_status",
        "is_synthetic_test",
        "clinical_interpretation",
        "method",
    ]

    def __init__(
        self,
        fps,
        landmarks=("left_wrist", "right_wrist"),
        min_observability=90.0,
        window_seconds=8.0,
        stride_seconds=4.0,
        max_frequency=5.0,
    ):

        self.estimator = FrequencyEstimator(fps=fps, max_frequency=max_frequency)

        if not 0 < min_observability <= 100:
            raise ValueError("Invalid observability threshold.")

        if not 0 < stride_seconds <= window_seconds:
            raise ValueError("Invalid window configuration.")

        if window_seconds < self.estimator.min_duration:
            raise ValueError("Analysis window is too short.")

        self.fps = fps
        self.landmarks = set(landmarks)
        self.min_observability = min_observability

        self.window_samples = round(
            window_seconds * fps
        ) + 1

        self.stride_samples = max(
            1, round(stride_seconds * fps)
        )

    @staticmethod
    def is_true(value):
        return str(value).strip().lower() in {
            "true", "1"
        }

    def _rests(self, rows):
        """Find sustained near-still positions within one visible landmark run."""
        # A narrow band relative to the minimum accepted cycle amplitude.
        # Check both axes so a turning point on one axis need not split motion.
        band = self.estimator.min_amplitude / 10
        start = 0
        low = high = None
        for i, row in enumerate(rows):
            point = (float(row["smoothed_normalized_x"]),
                     float(row["smoothed_normalized_y"]))
            if not all(math.isfinite(v) for v in point):
                return
            if low is None:
                low = high = point
                continue
            low = tuple(map(min, low, point))
            high = tuple(map(max, high, point))
            if max(high[0] - low[0], high[1] - low[1]) <= band:
                continue
            if i - start >= 4 and rows[i-1]["timestamp_seconds"] - rows[start]["timestamp_seconds"] >= 0.75:
                yield start, i
            start = i
            low = high = point
        if len(rows) - start >= 4 and rows[-1]["timestamp_seconds"] - rows[start]["timestamp_seconds"] >= 0.75:
            yield start, len(rows)

    def _windows(self, rows):

        # Always evaluate the complete continuous run.

        yield rows

        # Additionally evaluate local windows.

        if len(rows) <= self.window_samples:
            return

        starts = set(
            range(
                0,
                len(rows) - self.window_samples + 1,
                self.stride_samples,
            )
        )

        starts.add(
            len(rows) - self.window_samples
        )

        for start in sorted(starts):

            yield rows[
                start:start + self.window_samples
            ]

    def detect(
        self,
        records,
        session_id,
        is_synthetic_test=False,
    ):

        if not str(session_id).strip():
            raise ValueError("Session ID required.")

        groups = defaultdict(list)
        reasons = Counter()
        seen = set()

        input_records = 0

        for record in records:

            input_records += 1

            if "session_id" in record and str(record["session_id"]) != str(session_id):
                raise ValueError("Repetition input session mismatch.")

            if record["landmark_name"] not in self.landmarks:
                continue

            if not self.is_true(
                record["smoothing_available"]
            ):
                continue

            if not self.is_true(
                record["track_confirmed"]
            ):
                continue

            row = dict(record)

            row["frame_index"] = int(
                row["frame_index"]
            )

            row["track_id"] = int(
                row["track_id"]
            )

            row["timestamp_seconds"] = float(
                row["timestamp_seconds"]
            )

            key = (
                row["track_id"],
                row["landmark_name"],
                row["frame_index"],
            )

            if key in seen:
                raise ValueError(
                    f"Duplicate signal observation: {key}"
                )

            seen.add(key)

            run_id = row["smoothing_run_id"]

            if not run_id:
                raise ValueError("Missing smoothing run ID.")

            groups[
                (
                    row["track_id"],
                    row["landmark_name"],
                    run_id,
                )
            ].append(row)

        candidates = []

        analysed_windows = 0
        eligible_runs = 0
        suppressed_candidates = 0
        continuous_windows = 0

        for (track_id, landmark, run_id), rows in sorted(
            groups.items()
        ):

            rows.sort(
                key=lambda row: row["frame_index"]
            )

            span = (
                rows[-1]["timestamp_seconds"]
                - rows[0]["timestamp_seconds"]
            )

            if span < self.estimator.min_duration:

                reasons["insufficient_run_duration"] += 1
                continue

            eligible_runs += 1

            local_candidates = []

            rests = list(self._rests(rows))
            boundaries = [(rows[a]["frame_index"], rows[b-1]["frame_index"])
                          for a, b in rests]

            def analysis_windows():
                # Retain baseline windows for coverage, including observable rest.
                yield from self._windows(rows)
                start = 0
                for a, b in rests:
                    if a - start > self.fps * self.estimator.min_duration:
                        yield from self._windows(rows[start:a])
                    start = b
                if rests and len(rows) - start > self.fps * self.estimator.min_duration:
                    yield from self._windows(rows[start:])

            for window in analysis_windows():

                analysed_windows += 1

                times = [
                    row["timestamp_seconds"]
                    for row in window
                ]

                frames = [
                    row["frame_index"]
                    for row in window
                ]

                if any(
                    current - previous != 1
                    for previous, current in zip(
                        frames, frames[1:]
                    )
                ):

                    reasons["discontinuous_frame_indices"] += 1
                    continue

                usable_window = False
                for axis in ["x", "y"]:

                    values = [
                        float(
                            row[
                                f"smoothed_normalized_{axis}"
                            ]
                        )
                        for row in window
                    ]

                    evidence = self.estimator.estimate(
                        times,
                        values,
                    )

                    # Count each window once if either axis passed input validation.
                    if not usable_window and evidence["reason"] not in {
                        "insufficient_samples", "non_finite_signal",
                        "discontinuous_or_irregular_timestamps", "insufficient_duration",
                    }:
                        continuous_windows += 1
                        usable_window = True

                    if not evidence["periodicity_supported"]:

                        reasons[
                            evidence["reason"]
                            or "unsupported_periodicity"
                        ] += 1

                        continue

                    first = evidence["peak_indices"][0]
                    last = evidence["peak_indices"][-1]

                    start_frame = frames[first]
                    end_frame = frames[last]

                    if any(start_frame < a and end_frame > b for a, b in boundaries):
                        reasons["spans_visible_rest"] += 1
                        continue

                    start_seconds = times[first]
                    end_seconds = times[last]

                    expected_samples = (
                        end_frame - start_frame + 1
                    )

                    observable_samples = last - first + 1

                    coverage = (
                        observable_samples
                        / expected_samples * 100
                    )

                    if coverage < self.min_observability:

                        reasons[
                            "insufficient_event_observability"
                        ] += 1

                        continue

                    cv = evidence["recurrence_cv"]

                    regularity = max(
                        0.0,
                        1.0 - cv / self.estimator.max_cycle_cv,
                    )

                    spectral_agreement = max(
                        0.0,
                        1.0 - abs(
                            evidence["dominant_frequency_hz"]
                            - evidence["cycle_frequency_hz"]
                        ) / evidence["frequency_resolution_hz"],
                    )

                    # Experimental technical evidence score.
                    # Not a probability or clinical confidence.

                    confidence = 100 * (
                        0.50 * regularity
                        + 0.25 * spectral_agreement
                        + 0.25 * coverage / 100
                    )

                    duration = end_seconds - start_seconds

                    if not math.isfinite(confidence):
                        raise ValueError("Invalid evidence score.")

                    event = {
                        "session_id": str(session_id),
                        "track_id": track_id,
                        "landmark": landmark,
                        "signal_axis": axis,
                        "smoothing_run_id": run_id,
                        "start_frame": start_frame,
                        "end_frame": end_frame,
                        "start_seconds": round(start_seconds, 6),
                        "end_seconds": round(end_seconds, 6),
                        "duration_seconds": round(duration, 6),
                        "frequency_hz": round(
                            evidence["cycle_frequency_hz"], 6
                        ),
                        "dominant_frequency_hz": round(
                            evidence["dominant_frequency_hz"], 6
                        ),
                        "cycle_count": evidence["cycle_count"],
                        "recurrence_cv": round(cv, 6),
                        "amplitude": round(
                            evidence["amplitude"], 6
                        ),
                        "mean_cycle_amplitude": round(
                            evidence["mean_cycle_amplitude"], 6
                        ),
                        "observable_samples": observable_samples,
                        "expected_samples": expected_samples,
                        "observability_percentage": round(
                            coverage, 2
                        ),
                        "confidence": round(confidence, 2),
                        "confidence_method": (
                            "experimental_signal_evidence_v1"
                        ),
                        "candidate_detected": True,
                        "candidate_status": (
                            "synthetic_test_candidate"
                            if is_synthetic_test
                            else "candidate_requires_visual_review"
                        ),
                        "tracking_warning": (
                            ""
                            if is_synthetic_test
                            else "identity_not_visually_verified"
                        ),
                        "review_required": not is_synthetic_test,
                        "review_status": (
                            "not_applicable_synthetic"
                            if is_synthetic_test
                            else "pending"
                        ),
                        "is_synthetic_test": is_synthetic_test,
                        "clinical_interpretation": "not_performed",
                        "method": "repetition_detector_v1",
                    }

                    local_candidates.append(event)

            # Prefer longer cycle evidence and then stronger
            # technical evidence when intervals overlap.

            local_candidates.sort(
                key=lambda event: (
                    event["cycle_count"],
                    event["duration_seconds"],
                    event["confidence"],
                    event["mean_cycle_amplitude"],
                ),
                reverse=True,
            )

            selected = []

            for event in local_candidates:

                overlaps = any(
                    event["start_frame"] <= other["end_frame"]
                    and event["end_frame"] >= other["start_frame"]
                    for other in selected
                )

                if overlaps:

                    suppressed_candidates += 1
                    continue

                selected.append(event)

            candidates.extend(selected)

        candidates.sort(
            key=lambda event: (
                event["start_frame"],
                event["track_id"],
                event["landmark"],
            )
        )

        for event in candidates:

            identity = (
                f"{session_id}|"
                f"{event['track_id']}|"
                f"{event['landmark']}|"
                f"{event['smoothing_run_id']}|"
                f"{event['start_frame']}|"
                f"{event['end_frame']}"
            )

            event["candidate_id"] = str(
                uuid5(NAMESPACE_URL, identity)
            )

        summary = {
            "session_id": str(session_id),
            "input_records": input_records,
            "selected_landmarks": sorted(self.landmarks),
            "available_signal_runs": len(groups),
            "eligible_signal_runs": eligible_runs,
            "analysed_windows": analysed_windows,
            "continuous_windows": continuous_windows,
            "candidate_count": len(candidates),
            "suppressed_overlapping_candidates": (
                suppressed_candidates
            ),
            "evidence_rejection_reasons": dict(reasons),
            "is_synthetic_test": is_synthetic_test,
            "analysis_status": (
                "insufficient_continuous_observation"
                if continuous_windows == 0
                else "candidates_require_review"
                if candidates and not is_synthetic_test
                else "analysis_completed"
            ),
            "method": "repetition_detector_v1",
        }

        return candidates, summary
