"""Estimate an approximate head region from observable pose landmarks."""

import math


class HeadRegionEstimator:
    """Estimate a visual head ellipse without identifying the person."""

    FACE_LANDMARKS = (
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
    )

    def __init__(self, min_face_landmarks=4):
        self.min_face_landmarks = min_face_landmarks

    @staticmethod
    def _point(record):
        if not record or not record.get("observable"):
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
    def _unavailable(reason, count=0):
        return {
            "available": False,
            "center": None,
            "axes": None,
            "angle": None,
            "observable_face_landmarks": count,
            "reason": reason,
            "method": "facial_landmark_ellipse_v1",
        }

    def estimate(self, landmarks, frame_width, frame_height):

        if frame_width <= 0 or frame_height <= 0:
            raise ValueError("Invalid frame dimensions.")

        records = {
            record["landmark_name"]: record
            for record in landmarks
        }

        points = {}

        for name in self.FACE_LANDMARKS:

            point = self._point(records.get(name))

            if point is None:
                continue

            x, y = point

            if 0 <= x < frame_width and 0 <= y < frame_height:
                points[name] = point

        count = len(points)

        if count < self.min_face_landmarks:
            return self._unavailable(
                "insufficient_facial_landmarks",
                count,
            )

        xs = [point[0] for point in points.values()]
        ys = [point[1] for point in points.values()]

        xmin, xmax = min(xs), max(xs)
        ymin, ymax = min(ys), max(ys)

        face_width = xmax - xmin
        face_height = ymax - ymin

        if face_width < 3 or face_height < 3:
            return self._unavailable(
                "insufficient_facial_extent",
                count,
            )

        left_ear = points.get("left_ear")
        right_ear = points.get("right_ear")

        if left_ear is not None and right_ear is not None:

            ear_distance = math.hypot(
                left_ear[0] - right_ear[0],
                left_ear[1] - right_ear[1],
            )

            face_width = max(face_width, ear_distance)

        center_x = (xmin + xmax) / 2

        # Extend upward to approximate the forehead.
        center_y = (ymin + ymax) / 2 - face_height * 0.25

        radius_x = max(face_width * 0.70, 4)

        radius_y = max(
            face_height * 1.15,
            radius_x * 1.15,
        )

        left_shoulder = self._point(
            records.get("left_shoulder")
        )

        right_shoulder = self._point(
            records.get("right_shoulder")
        )

        if (
            left_shoulder is not None
            and right_shoulder is not None
        ):

            shoulder_width = math.hypot(
                left_shoulder[0] - right_shoulder[0],
                left_shoulder[1] - right_shoulder[1],
            )

            if (
                shoulder_width >= 5
                and radius_x * 2 > shoulder_width * 2
            ):
                return self._unavailable(
                    "inconsistent_head_scale",
                    count,
                )

        if not (
            0 <= center_x < frame_width
            and 0 <= center_y < frame_height
        ):
            return self._unavailable(
                "estimated_head_outside_frame",
                count,
            )

        if (
            radius_x > frame_width / 2
            or radius_y > frame_height / 2
        ):
            return self._unavailable(
                "estimated_head_region_too_large",
                count,
            )

        return {
            "available": True,
            "center": [
                int(round(center_x)),
                int(round(center_y)),
            ],
            "axes": [
                int(round(radius_x)),
                int(round(radius_y)),
            ],
            "angle": 0.0,
            "observable_face_landmarks": count,
            "reason": None,
            "method": "facial_landmark_ellipse_v1",
        }
