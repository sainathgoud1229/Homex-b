"""Unified, reviewable observation events for SAACHIVYA MEDICAL."""

import math
from uuid import uuid5, NAMESPACE_URL


def format_timestamp(seconds):
    milliseconds = max(0, round(seconds * 1000))

    hours, remainder = divmod(milliseconds, 3600000)
    minutes, remainder = divmod(remainder, 60000)
    secs, ms = divmod(remainder, 1000)

    return f"{hours:02}:{minutes:02}:{secs:02}.{ms:03}"


class ObservationEventEngine:

    SIGNALS = {
        "left_hand_raised": (
            "posture",
            "left_upper_limb",
            "Left wrist observed above shoulder level."
        ),
        "right_hand_raised": (
            "posture",
            "right_upper_limb",
            "Right wrist observed above shoulder level."
        ),
        "walking_like_candidate": (
            "walking_like",
            "lower_limbs",
            "Alternating leg movement supported by recent observations."
        ),
        "front_facing_candidate": (
            "orientation",
            "torso",
            "Torso geometry consistent with front-facing orientation."
        ),
        "back_facing_candidate": (
            "orientation",
            "torso",
            "Torso geometry consistent with back-facing orientation."
        ),
        "frontal_plane_candidate": (
            "orientation",
            "torso",
            "Broad torso projection; front or back unresolved."
        ),
        "side_on_candidate": (
            "orientation",
            "torso",
            "Torso geometry consistent with side-on orientation."
        ),
    }

    def __init__(self, fps, minimum_support_seconds=0.25):

        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("FPS must be positive and finite.")

        if (
            not math.isfinite(minimum_support_seconds)
            or minimum_support_seconds <= 0
        ):
            raise ValueError("Invalid minimum support duration.")

        self.fps = fps
        self.minimum_support_seconds = minimum_support_seconds

    @staticmethod
    def _eligible(row):

        return (
            row.get("track_confirmed") is True
            and row.get("pose_available") is True
            and row.get("quality_status") in {"valid", "partial"}
        )

    def _signals(self, row):

        if not self._eligible(row):
            return set()

        signals = set()

        posture = row.get("posture", {})

        if posture.get("analysis_available") is True:

            if posture.get("left_arm") == "raised":
                signals.add("left_hand_raised")

            if posture.get("right_arm") == "raised":
                signals.add("right_hand_raised")

        walking = row.get("walking", {})

        if (
            walking.get("analysis_available") is True
            and walking.get("walking_like_candidate") is True
            and walking.get("track_id") == row.get("track_id")
        ):
            signals.add("walking_like_candidate")

        orientation = row.get("body_orientation", {})

        if orientation.get("analysis_available") is True:

            status = orientation.get("orientation_status")

            if status in {
                "front_facing_candidate",
                "back_facing_candidate",
                "frontal_plane_candidate",
                "side_on_candidate",
            }:
                signals.add(status)

        return signals

    @staticmethod
    def _event(
        session_id,
        track_id,
        code,
        event_type,
        body_region,
        description,
        start_seconds,
        end_seconds,
        interval_basis,
        method,
        source_candidate_id=None,
        frequency_hz=None,
        confidence=None,
        confidence_method=None,
        observability_percentage=None,
        cycle_count=None,
    ):

        identity = "|".join(map(str, [
            session_id,
            track_id,
            code,
            round(start_seconds, 6),
            round(end_seconds, 6),
            source_candidate_id,
        ]))

        return {
            "event_id": str(uuid5(NAMESPACE_URL, identity)),
            "session_id": str(session_id),
            "track_id": track_id,
            "event_type": event_type,
            "event_code": code,
            "body_region": body_region,
            "movement_description": description,
            "start_timestamp": format_timestamp(start_seconds),
            "end_timestamp": format_timestamp(end_seconds),
            "start_seconds": round(start_seconds, 6),
            "end_seconds": round(end_seconds, 6),
            "duration_seconds": round(
                end_seconds - start_seconds, 6
            ),
            "frequency_hz": frequency_hz,
            "cycle_count": cycle_count,
            "confidence": confidence,
            "confidence_method": confidence_method,
            "observability_status": "supporting_observations_available",
            "observability_percentage": observability_percentage,
            "interval_basis": interval_basis,
            "source_candidate_id": source_candidate_id,
            "method": method,
            "review_required": True,
            "review_status": "pending",
            "tracking_warning": "identity_not_visually_verified",
            "clinical_interpretation": "not_performed",
        }

    def build(
        self,
        records,
        session_id,
        target_track_id,
        repetition_candidates=(),
    ):

        if type(target_track_id) is not int or target_track_id < 1:
            raise ValueError("Explicit positive target ID required.")

        if not str(session_id).strip():
            raise ValueError("Session ID required.")

        selected = sorted(
            [
                row for row in records
                if row.get("track_id") == target_track_id
            ],
            key=lambda row: row["frame_index"],
        )

        events = []
        active = {}
        previous_frame = None

        def close_signal(code):

            first, last = active.pop(code)

            start = first / self.fps

            # End-exclusive frame-support interval.
            end = (last + 1) / self.fps

            if end - start + 1e-9 < self.minimum_support_seconds:
                return

            event_type, region, description = self.SIGNALS[code]

            events.append(self._event(
                session_id=session_id,
                track_id=target_track_id,
                code=code,
                event_type=event_type,
                body_region=region,
                description=description,
                start_seconds=start,
                end_seconds=end,
                interval_basis="frame_support_end_exclusive",
                method="continuous_observation_aggregation_v1",
            ))

        for row in selected:

            frame = row["frame_index"]

            if type(frame) is not int or frame < 0:
                raise ValueError("Invalid frame index.")

            if str(row["session_id"]) != str(session_id):
                raise ValueError("Session mismatch.")

            if frame == previous_frame:
                raise ValueError("Duplicate target frame.")

            if (
                previous_frame is not None
                and frame != previous_frame + 1
            ):

                for code in list(active):
                    close_signal(code)

            signals = self._signals(row)

            for code in list(active):

                if code not in signals:
                    close_signal(code)

            for code in sorted(signals):

                if code in active:
                    active[code][1] = frame
                else:
                    active[code] = [frame, frame]

            previous_frame = frame

        for code in list(active):
            close_signal(code)

        # Normalize existing repetition candidates without
        # changing their original evidence or boundaries.

        for candidate in repetition_candidates:

            if candidate.get("track_id") != target_track_id:
                continue

            if str(candidate["session_id"]) != str(session_id):
                raise ValueError("Repetition session mismatch.")

            if candidate.get("is_synthetic_test") is not False:
                continue

            if candidate.get("candidate_detected") is not True:
                continue

            start = float(candidate["start_seconds"])
            end = float(candidate["end_seconds"])

            if not (
                math.isfinite(start)
                and math.isfinite(end)
                and 0 <= start < end
            ):
                raise ValueError("Invalid repetition interval.")

            landmark = candidate["landmark"]

            description = (
                "Candidate recurring movement involving "
                + landmark.replace("_", " ")
                + "."
            )

            event = self._event(
                session_id=session_id,
                track_id=target_track_id,
                code="repetitive_movement_candidate",
                event_type="repetition",
                body_region=landmark,
                description=description,
                start_seconds=start,
                end_seconds=end,
                interval_basis="source_detector_cycle_boundaries",
                method=candidate["method"],
                source_candidate_id=candidate["candidate_id"],
                frequency_hz=candidate["frequency_hz"],
                confidence=candidate["confidence"],
                confidence_method=candidate["confidence_method"],
                observability_percentage=candidate[
                    "observability_percentage"
                ],
                cycle_count=candidate["cycle_count"],
            )

            events.append(event)

        events.sort(key=lambda row: (
            row["start_seconds"],
            row["end_seconds"],
            row["event_code"],
            row["event_id"],
        ))

        ids = [row["event_id"] for row in events]

        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate event IDs.")

        return events
