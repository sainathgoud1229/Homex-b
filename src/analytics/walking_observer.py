"""Observation-aware lower-body temporal movement analysis."""

import math
from collections import deque


class WalkingObserver:
    """Identify candidate alternating-leg movement patterns.

    This is a heuristic observation engine, not a validated
    walking classifier or clinical assessment.
    """

    REQUIRED_LANDMARKS = (
        "left_hip",
        "left_knee",
        "left_ankle",
        "right_hip",
        "right_knee",
        "right_ankle",
    )

    def __init__(
        self,
        fps,
        window_seconds=6.0,
        minimum_duration=2.0,
        minimum_flexion_difference=20.0,
        minimum_phase_seconds=0.1,
        maximum_phase_interval=2.0,
        minimum_phases=4,
    ):
        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("FPS must be positive.")

        if not 0 < minimum_duration <= window_seconds:
            raise ValueError("Invalid observation duration.")

        if not 0 < minimum_flexion_difference <= 180:
            raise ValueError("Invalid flexion threshold.")

        if not 0 < minimum_phase_seconds <= maximum_phase_interval:
            raise ValueError("Invalid phase configuration.")

        if minimum_phases < 2:
            raise ValueError("At least two phases are required.")

        self.fps = fps
        self.window_seconds = window_seconds
        self.minimum_duration = minimum_duration
        self.minimum_flexion_difference = (
            minimum_flexion_difference
        )
        self.minimum_phase_samples = max(
            1, math.ceil(minimum_phase_seconds * fps)
        )
        self.maximum_phase_interval = maximum_phase_interval
        self.minimum_phases = minimum_phases

        self.maximum_samples = (
            math.floor(window_seconds * fps) + 1
        )

        self.histories = {}
        self.last_frame_index = None

    @staticmethod
    def _point(record):
        if not record:
            return None

        if str(record.get("observable", False)).lower() not in {
            "true", "1"
        }:
            return None

        try:
            x = float(record["x"])
            y = float(record["y"])
        except (KeyError, TypeError, ValueError):
            return None

        if not math.isfinite(x) or not math.isfinite(y):
            return None

        return x, y

    @staticmethod
    def knee_flexion(hip, knee, ankle):
        """Return image-plane knee flexion in degrees."""

        u = (
            hip[0] - knee[0],
            hip[1] - knee[1],
        )

        v = (
            ankle[0] - knee[0],
            ankle[1] - knee[1],
        )

        denominator = math.hypot(*u) * math.hypot(*v)

        if denominator <= 1e-8:
            return None

        cosine = (
            u[0] * v[0] + u[1] * v[1]
        ) / denominator

        cosine = max(-1.0, min(1.0, cosine))

        angle = math.degrees(math.acos(cosine))

        return 180.0 - angle

    def _extract_flexion(self, person):
        records = {
            row["landmark_name"]: row
            for row in person.get("landmarks", [])
        }

        points = {
            name: self._point(records.get(name))
            for name in self.REQUIRED_LANDMARKS
        }

        if any(point is None for point in points.values()):
            return None

        left = self.knee_flexion(
            points["left_hip"],
            points["left_knee"],
            points["left_ankle"],
        )

        right = self.knee_flexion(
            points["right_hip"],
            points["right_knee"],
            points["right_ankle"],
        )

        if left is None or right is None:
            return None

        return left, right

    def _alternating_phases(self, history):
        """Extract persistent alternating flexion phases."""

        runs = []
        current_sign = None
        start = None
        count = 0

        for frame_index, difference in history:

            if difference >= self.minimum_flexion_difference:
                sign = 1
            elif difference <= -self.minimum_flexion_difference:
                sign = -1
            else:
                sign = 0

            if sign != current_sign:

                if (
                    current_sign in {-1, 1}
                    and count >= self.minimum_phase_samples
                ):
                    runs.append((start, current_sign))

                current_sign = sign
                start = frame_index
                count = 1

            else:
                count += 1

        if (
            current_sign in {-1, 1}
            and count >= self.minimum_phase_samples
        ):
            runs.append((start, current_sign))

        alternating = []

        for frame_index, sign in runs:

            if alternating:

                previous_frame, previous_sign = alternating[-1]

                interval = (
                    frame_index - previous_frame
                ) / self.fps

                if interval > self.maximum_phase_interval:
                    alternating = []

                elif previous_sign == sign:
                    continue

            alternating.append((frame_index, sign))

        return alternating

    @staticmethod
    def _result(track_id, status):
        return {
            "track_id": track_id,
            "walking_status": status,
            "analysis_available": False,
            "walking_like_candidate": False,
            "left_knee_flexion_degrees": None,
            "right_knee_flexion_degrees": None,
            "continuous_observation_seconds": 0.0,
            "alternating_phases": 0,
            "method": "alternating_knee_flexion_2d_v1",
        }

    def reset(self):
        self.histories.clear()
        self.last_frame_index = None

    def observe_frame(self, frame_index, people):
        """Process all people in one sequential video frame."""

        if self.last_frame_index is not None:

            if frame_index <= self.last_frame_index:
                raise ValueError("Frames must be increasing.")

            if frame_index != self.last_frame_index + 1:
                self.histories.clear()

        self.last_frame_index = frame_index

        ids = [
            person["track_id"]
            for person in people
            if person.get("track_id") is not None
        ]

        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate track IDs.")

        # Never continue a signal across a missing person frame.
        for track_id in list(self.histories):

            if track_id not in ids:
                del self.histories[track_id]

        results = []

        for person in people:

            track_id = person.get("track_id")

            if (
                track_id is None
                or not person.get("track_confirmed", False)
            ):
                self.histories.pop(track_id, None)

                results.append(
                    self._result(track_id, "track_unconfirmed")
                )
                continue

            quality = person.get(
                "quality", {}
            ).get("quality_status")

            if (
                not person.get("pose_available", False)
                or quality not in {"valid", "partial"}
            ):
                self.histories.pop(track_id, None)

                results.append(
                    self._result(track_id, "pose_unavailable")
                )
                continue

            flexion = self._extract_flexion(person)

            if flexion is None:
                self.histories.pop(track_id, None)

                results.append(
                    self._result(
                        track_id, "lower_body_unavailable"
                    )
                )
                continue

            left, right = flexion

            history = self.histories.setdefault(
                track_id,
                deque(maxlen=self.maximum_samples),
            )

            history.append(
                (frame_index, left - right)
            )

            duration = (
                history[-1][0] - history[0][0]
            ) / self.fps

            result = self._result(
                track_id,
                "insufficient_continuous_observation",
            )

            result.update({
                "left_knee_flexion_degrees": round(left, 3),
                "right_knee_flexion_degrees": round(right, 3),
                "continuous_observation_seconds": round(
                    duration, 6
                ),
            })

            if duration >= self.minimum_duration:

                phases = self._alternating_phases(history)

                supported = (
                    len(phases) >= self.minimum_phases
                )

                result.update({
                    "analysis_available": True,
                    "alternating_phases": len(phases),
                    "walking_like_candidate": supported,
                    "walking_status": (
                        "walking_like_candidate"
                        if supported
                        else "alternating_pattern_not_supported"
                    ),
                })

            results.append(result)

        return results
