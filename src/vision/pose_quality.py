"""Technical pose-quality validation using 2D geometry."""

import math


class PoseQualityValidator:
    """Flag potentially unreliable pose observations."""

    def __init__(
        self,
        min_observable_landmarks=15,
        min_pose_confidence=0.5,
        max_limb_ratio=3.0,
    ):
        self.min_observable_landmarks = min_observable_landmarks
        self.min_pose_confidence = min_pose_confidence
        self.max_limb_ratio = max_limb_ratio

    @staticmethod
    def _point(record):
        if not record or not record.get("observable"):
            return None

        try:
            x = float(record["x"])
            y = float(record["y"])
        except (TypeError, ValueError, KeyError):
            return None

        if not math.isfinite(x) or not math.isfinite(y):
            return None

        return x, y

    @staticmethod
    def _distance(a, b):
        if a is None or b is None:
            return None

        return math.hypot(a[0] - b[0], a[1] - b[1])

    @staticmethod
    def _midpoint(a, b):
        if a is None or b is None:
            return None

        return (
            (a[0] + b[0]) / 2,
            (a[1] + b[1]) / 2,
        )

    def evaluate(self, landmarks, pose_confidence=None):

        records = {
            record["landmark_name"]: record
            for record in landmarks
        }

        def point(name):
            return self._point(records.get(name))

        observable = sum(
            self._point(record) is not None
            for record in records.values()
        )

        warnings = []
        unavailable = []
        measurements = {}

        if observable < self.min_observable_landmarks:
            unavailable.append("insufficient_observable_landmarks")

        try:
            confidence = float(pose_confidence)
        except (TypeError, ValueError):
            confidence = None

        if confidence is None or not math.isfinite(confidence):
            unavailable.append("pose_confidence_unavailable")
        elif confidence < self.min_pose_confidence:
            warnings.append("low_pose_confidence")

        ls = point("left_shoulder")
        rs = point("right_shoulder")
        lh = point("left_hip")
        rh = point("right_hip")

        shoulder_width = self._distance(ls, rs)
        hip_width = self._distance(lh, rh)

        torso_length = self._distance(
            self._midpoint(ls, rs),
            self._midpoint(lh, rh),
        )

        measurements["shoulder_width"] = shoulder_width
        measurements["hip_width"] = hip_width
        measurements["torso_length"] = torso_length

        if shoulder_width is None:
            unavailable.append("shoulders_not_observable")
        elif shoulder_width < 2:
            warnings.append("shoulder_width_too_small")

        if hip_width is None:
            unavailable.append("hips_not_observable")

        if torso_length is None:
            unavailable.append("torso_not_observable")
        elif torso_length < 2:
            warnings.append("torso_length_too_small")

        if (
            shoulder_width is not None
            and torso_length is not None
            and shoulder_width >= 2
        ):
            ratio = torso_length / shoulder_width
            measurements["torso_shoulder_ratio"] = round(ratio, 4)

            if ratio < 0.25 or ratio > 5:
                warnings.append("unusual_torso_proportion")

        segments = [
            ("upper_arm", "shoulder", "elbow"),
            ("forearm", "elbow", "wrist"),
            ("thigh", "hip", "knee"),
            ("lower_leg", "knee", "ankle"),
        ]

        for name, start, end in segments:

            left = self._distance(
                point(f"left_{start}"),
                point(f"left_{end}"),
            )

            right = self._distance(
                point(f"right_{start}"),
                point(f"right_{end}"),
            )

            measurements[f"left_{name}"] = left
            measurements[f"right_{name}"] = right

            if left is None or right is None:
                unavailable.append(f"{name}_comparison_unavailable")
                continue

            if min(left, right) < 2:
                warnings.append(f"{name}_segment_too_small")
                continue

            ratio = max(left, right) / min(left, right)

            measurements[f"{name}_symmetry_ratio"] = round(ratio, 4)

            if ratio > self.max_limb_ratio:
                warnings.append(f"unusual_{name}_asymmetry")

        if warnings:
            status = "review_required"
        elif unavailable:
            status = "partial"
        else:
            status = "valid"

        return {
            "quality_status": status,
            "observable_landmarks": observable,
            "observability_percentage": round(observable / 33 * 100, 2),
            "warnings": warnings,
            "unavailable_checks": unavailable,
            "measurements": measurements,
            "quality_method": "heuristic_2d_geometry_v1",
        }
