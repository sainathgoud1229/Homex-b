"""Rule-based posture observations from observable pose landmarks."""

import math
from typing import Any


def upload_posture_status(status: str, left: str, right: str) -> str:
    """Keep observed arm information in uploaded-video reports only."""
    if status != "unknown":
        return status
    if right == "unknown" and left in ("lowered", "shoulder_level"):
        return f"left_{left}_right_unknown"
    if left == "unknown" and right in ("lowered", "shoulder_level"):
        return f"right_{right}_left_unknown"
    return status


class PostureEstimator:
    """Estimate arm posture using image-space body geometry."""

    def __init__(self, raised_threshold: float = 0.15):
        if raised_threshold <= 0:
            raise ValueError("raised_threshold must be positive.")

        self.raised_threshold = raised_threshold

    @staticmethod
    def _get_point(landmarks, name):
        point = landmarks.get(name)

        if point is None:
            return None

        observable = str(
            point.get("observable", False)
        ).strip().lower() in {"true", "1", "yes"}

        if not observable:
            return None

        try:
            x = float(point["x"])
            y = float(point["y"])
        except (KeyError, TypeError, ValueError):
            return None

        if not math.isfinite(x) or not math.isfinite(y):
            return None

        return x, y

    def estimate(self, records: list[dict]) -> dict[str, Any]:
        landmarks = {
            record["landmark_name"]: record
            for record in records
        }

        left_shoulder = self._get_point(
            landmarks, "left_shoulder"
        )

        right_shoulder = self._get_point(
            landmarks, "right_shoulder"
        )

        result = {
            "left_arm": "unknown",
            "right_arm": "unknown",
            "hand_raise_status": "unknown",
            "left_arm_direction": "unknown",
            "right_arm_direction": "unknown",
            "analysis_available": False,
        }

        if left_shoulder is None or right_shoulder is None:
            return result

        shoulder_width = math.dist(
            left_shoulder, right_shoulder
        )

        if shoulder_width < 1e-6:
            return result

        threshold = (
            shoulder_width * self.raised_threshold
        )

        for side in ("left", "right"):
            shoulder = self._get_point(
                landmarks, f"{side}_shoulder"
            )

            wrist = self._get_point(
                landmarks, f"{side}_wrist"
            )

            if shoulder is None or wrist is None:
                continue

            dx = wrist[0] - shoulder[0]
            dy = wrist[1] - shoulder[1]

            if dy < -threshold:
                state = "raised"
            elif dy > threshold:
                state = "lowered"
            else:
                state = "shoulder_level"

            if math.hypot(dx, dy) < threshold:
                direction = "near_shoulder"

            elif abs(dy) >= abs(dx):
                direction = "up" if dy < 0 else "down"

            else:
                direction = (
                    "image_right" if dx > 0 else "image_left"
                )

            result[f"{side}_arm"] = state
            result[f"{side}_arm_direction"] = direction

        left = result["left_arm"]
        right = result["right_arm"]

        result["analysis_available"] = (
            left != "unknown" or right != "unknown"
        )

        if left == "raised" and right == "raised":
            status = "both_hands_raised"

        elif left == "raised" and right == "unknown":
            status = "left_raised_right_unknown"

        elif right == "raised" and left == "unknown":
            status = "right_raised_left_unknown"

        elif left == "raised":
            status = "left_hand_raised"

        elif right == "raised":
            status = "right_hand_raised"

        elif "unknown" in (left, right):
            status = "unknown"

        elif left == "lowered" and right == "lowered":
            status = "both_hands_lowered"

        else:
            status = "neither_hand_raised"

        result["hand_raise_status"] = status

        return result
