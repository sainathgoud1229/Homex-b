
"""Person detection and pose estimation pipeline.

Uses the existing OpenCV Zoo MediaPipe ONNX wrappers.
Coordinates are returned in the original input-frame coordinate system.
"""

from pathlib import Path

import cv2
import numpy as np

from src.vision.mp_persondet import MPPersonDet
from src.vision.mp_pose import MPPose
from src.vision.head_estimator import HeadRegionEstimator


POSE_LANDMARK_NAMES = [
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
    "left_shoulder",
    "right_shoulder",
    "left_elbow",
    "right_elbow",
    "left_wrist",
    "right_wrist",
    "left_pinky",
    "right_pinky",
    "left_index",
    "right_index",
    "left_thumb",
    "right_thumb",
    "left_hip",
    "right_hip",
    "left_knee",
    "right_knee",
    "left_ankle",
    "right_ankle",
    "left_heel",
    "right_heel",
    "left_foot_index",
    "right_foot_index",
]

POSE_CONNECTIONS = [
    (11, 12),
    (11, 13), (13, 15),
    (15, 17), (15, 19), (15, 21),
    (17, 19),
    (12, 14), (14, 16),
    (16, 18), (16, 20), (16, 22),
    (18, 20),
    (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27),
    (27, 29), (29, 31), (27, 31),
    (24, 26), (26, 28),
    (28, 30), (30, 32), (28, 32),
    (0, 1), (1, 2), (2, 3), (3, 7),
    (0, 4), (4, 5), (5, 6), (6, 8),
    (9, 10),
]

BODY_LANDMARK_INDICES = frozenset(range(11, 33))

BODY_CONNECTIONS = [
    (start, end)
    for start, end in POSE_CONNECTIONS
    if start in BODY_LANDMARK_INDICES
    and end in BODY_LANDMARK_INDICES
]


class PosePipeline:
    """Run person detection and pose estimation on an image frame."""

    def __init__(
        self,
        person_model_path,
        pose_model_path,
        detection_threshold=0.5,
        pose_threshold=0.5,
        landmark_threshold=0.5,
    ):
        self.person_model_path = Path(person_model_path)
        self.pose_model_path = Path(pose_model_path)
        self.landmark_threshold = landmark_threshold
        self.head_estimator = HeadRegionEstimator()

        if not self.person_model_path.is_file():
            raise FileNotFoundError(
                f"Person detector model not found: {self.person_model_path}"
            )

        if not self.pose_model_path.is_file():
            raise FileNotFoundError(
                f"Pose estimator model not found: {self.pose_model_path}"
            )

        self.person_detector = MPPersonDet(
            str(self.person_model_path),
            scoreThreshold=detection_threshold,
        )

        self.pose_estimator = MPPose(
            str(self.pose_model_path),
            confThreshold=pose_threshold,
        )

    def process_frame(self, frame):
        """Return annotated frame and landmark records for one frame."""

        if frame is None or frame.size == 0:
            raise ValueError("Input frame is empty.")

        if frame.ndim != 3 or frame.shape[2] != 3:
            raise ValueError("Expected a three-channel BGR image.")

        height, width = frame.shape[:2]
        annotated = frame.copy()

        detections = self.person_detector.infer(frame)

        if detections is None or len(detections) == 0:
            cv2.putText(
                annotated,
                "Person not detected",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 0, 255),
                2,
            )
            return annotated, [], {
                "person_detected": False,
                "pose_confidence": None,
                "landmarks_detected": 0,
            }

        # Prototype policy: process the highest-scoring detected person.
        best_index = int(np.argmax(detections[:, 12]))
        person = detections[best_index].copy()

        detector_confidence = float(person[12])

        # Pass a copy because the existing pose wrapper modifies detector
        # landmark coordinates during preprocessing.
        pose_result = self.pose_estimator.infer(frame, person.copy())

        if pose_result is None:
            return annotated, [], {
                "person_detected": True,
                "detector_confidence": detector_confidence,
                "pose_confidence": None,
                "landmarks_detected": 0,
            }

        pose_bbox, landmarks, world_landmarks, mask, heatmap, pose_confidence = (
            pose_result
        )

        landmarks = np.asarray(landmarks)

        if landmarks.ndim != 2 or landmarks.shape[0] < 33:
            raise RuntimeError(
                f"Expected at least 33 pose landmarks; got {landmarks.shape}."
            )

        records = []

        for index, name in enumerate(POSE_LANDMARK_NAMES):
            x, y, z, visibility, presence = map(
                float, landmarks[index, :5]
            )

            finite = np.all(
                np.isfinite([x, y, z, visibility, presence])
            )

            inside_frame = (
                finite and 0 <= x < width and 0 <= y < height
            )

            observable = (
                finite
                and visibility >= self.landmark_threshold
                and presence >= self.landmark_threshold
                and inside_frame
            )

            records.append({
                "landmark_index": index,
                "landmark_name": name,
                "x": x,
                "y": y,
                "z": z,
                "visibility": visibility,
                "presence": presence,
                "inside_frame": bool(inside_frame),
                "observable": bool(observable),
            })

        # Draw the person bounding box.
        x1, y1 = np.rint(pose_bbox[0]).astype(int)
        x2, y2 = np.rint(pose_bbox[1]).astype(int)

        x1 = int(np.clip(x1, 0, width - 1))
        x2 = int(np.clip(x2, 0, width - 1))
        y1 = int(np.clip(y1, 0, height - 1))
        y2 = int(np.clip(y2, 0, height - 1))

        cv2.rectangle(
            annotated,
            (x1, y1),
            (x2, y2),
            (255, 180, 0),
            2,
        )

        # Draw only landmarks passing the observability checks.
        for record in records:
            if (
                record["landmark_index"] in BODY_LANDMARK_INDICES
                and record["observable"]
            ):
                point = (
                    int(round(record["x"])),
                    int(round(record["y"])),
                )
                cv2.circle(annotated, point, 4, (0, 255, 0), -1)

        # Draw connections only when both endpoints are observable.
        for start_index, end_index in BODY_CONNECTIONS:
            start = records[start_index]
            end = records[end_index]

            if start["observable"] and end["observable"]:
                start_point = (
                    int(round(start["x"])),
                    int(round(start["y"])),
                )
                end_point = (
                    int(round(end["x"])),
                    int(round(end["y"])),
                )

                cv2.line(
                    annotated,
                    start_point,
                    end_point,
                    (0, 255, 255),
                    2,
                )

        # Facial points are used internally to estimate
        # the head region, but are not drawn individually.
        head = self.head_estimator.estimate(
            records,
            width,
            height,
        )

        if head["available"]:
            cv2.ellipse(
                annotated,
                tuple(head["center"]),
                tuple(head["axes"]),
                head["angle"],
                0,
                360,
                (255, 200, 0),
                2,
                cv2.LINE_AA,
            )

        # Preserve the original internal observability metric
        # for existing analytics and API compatibility.
        visible_count = sum(
            record["observable"] for record in records
        )

        body_visible_count = sum(
            record["observable"]
            for record in records
            if record["landmark_index"] in BODY_LANDMARK_INDICES
        )

        cv2.putText(
            annotated,
            f"Body landmarks: {body_visible_count}/22",
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 0),
            2,
        )

        return annotated, records, {
            "person_detected": True,
            "detector_confidence": detector_confidence,
            "pose_confidence": float(pose_confidence),
            "landmarks_detected": int(visible_count),
        }
