"""Observation-aware 2D torso orientation estimation."""

import math


class BodyOrientationEstimator:

    REQUIRED = (
        "left_shoulder",
        "right_shoulder",
        "left_hip",
        "right_hip",
    )

    def __init__(self, mirrored=None):
        if mirrored is not None and not isinstance(mirrored, bool):
            raise ValueError("mirrored must be True, False or None.")

        self.mirrored = mirrored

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
        except (TypeError, ValueError, KeyError):
            return None

        if not math.isfinite(x) or not math.isfinite(y):
            return None

        return x, y

    def estimate(self, person):

        result = {
            "orientation_status": "orientation_unavailable",
            "analysis_available": False,
            "shoulder_width_ratio": None,
            "hip_width_ratio": None,
            "camera_mirrored": self.mirrored,
            "method": "torso_projection_2d_v1",
        }

        if not person.get("pose_available", False):
            return result

        quality = person.get(
            "quality", {}
        ).get("quality_status")

        if quality not in {"valid", "partial"}:
            return result

        records = {
            row["landmark_name"]: row
            for row in person.get("landmarks", [])
        }

        points = [
            self._point(records.get(name))
            for name in self.REQUIRED
        ]

        if any(point is None for point in points):
            return result

        ls, rs, lh, rh = points

        shoulder_center = (
            (ls[0] + rs[0]) / 2,
            (ls[1] + rs[1]) / 2,
        )

        hip_center = (
            (lh[0] + rh[0]) / 2,
            (lh[1] + rh[1]) / 2,
        )

        torso_length = math.dist(
            shoulder_center,
            hip_center,
        )

        if torso_length < 10:
            return result

        shoulder_ratio = abs(ls[0] - rs[0]) / torso_length
        hip_ratio = abs(lh[0] - rh[0]) / torso_length

        result.update({
            "analysis_available": True,
            "shoulder_width_ratio": round(shoulder_ratio, 4),
            "hip_width_ratio": round(hip_ratio, 4),
            "orientation_status": "orientation_uncertain",
        })

        torso_dx = hip_center[0] - shoulder_center[0]
        torso_dy = hip_center[1] - shoulder_center[1]

        # Avoid strong leaning or inverted torso geometry.
        if torso_dy <= 0 or abs(torso_dx) > 0.5 * torso_dy:
            return result

        # Narrow horizontal torso projection.
        if shoulder_ratio <= 0.25 and hip_ratio <= 0.20:
            result["orientation_status"] = "side_on_candidate"
            return result

        # Broad horizontal torso projection.
        if shoulder_ratio >= 0.45 and hip_ratio >= 0.30:

            shoulder_order = ls[0] - rs[0]
            hip_order = lh[0] - rh[0]

            # Conflicting anatomical ordering is ambiguous.
            if shoulder_order * hip_order <= 0:
                return result

            if self.mirrored is None:
                status = "frontal_plane_candidate"
            else:
                front = shoulder_order > 0

                if self.mirrored:
                    front = not front

                status = (
                    "front_facing_candidate"
                    if front
                    else "back_facing_candidate"
                )

            result["orientation_status"] = status

        return result
