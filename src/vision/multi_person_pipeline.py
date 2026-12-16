"""Multi-person pose inference using existing MediaPipe ONNX models."""

import cv2
import numpy as np

from src.vision.pose_quality import PoseQualityValidator
from src.vision.head_estimator import HeadRegionEstimator
from src.vision.person_tracker import PersonTracker

from src.vision.pose_pipeline import (
    PosePipeline,
    POSE_LANDMARK_NAMES,
    POSE_CONNECTIONS,
)


class MultiPersonPosePipeline(PosePipeline):
    """Process multiple person detections independently."""

    def __init__(
        self,
        person_model_path,
        pose_model_path,
        detection_threshold=0.5,
        pose_threshold=0.5,
        landmark_threshold=0.5,
        max_persons=10,
    ):
        if not isinstance(max_persons, int) or max_persons < 1:
            raise ValueError("max_persons must be a positive integer.")

        super().__init__(
            person_model_path=person_model_path,
            pose_model_path=pose_model_path,
            detection_threshold=detection_threshold,
            pose_threshold=pose_threshold,
            landmark_threshold=landmark_threshold,
        )

        self.max_persons = max_persons
        self.head_estimator = HeadRegionEstimator()

        self.person_tracker = PersonTracker(
            max_missed_frames=15,
            max_center_distance=1.5,
            max_association_cost=0.85,
        )
        self.quality_validator = PoseQualityValidator(
            min_pose_confidence=pose_threshold
        )

    def process_frame(self, frame):
        """Return annotated frame, per-person results and frame summary."""

        if frame is None or frame.size == 0:
            raise ValueError("Input frame is empty.")

        if frame.ndim != 3 or frame.shape[2] != 3:
            raise ValueError("Expected a three-channel BGR image.")

        height, width = frame.shape[:2]
        annotated = frame.copy()

        detections = self.person_detector.infer(frame)

        if detections is None:
            detections = np.empty((0, 13))

        detections = np.asarray(detections)

        if detections.ndim != 2 or detections.shape[1] != 13:
            raise RuntimeError("Unexpected person detector output.")

        total_detections = len(detections)

        ranked = sorted(
            detections,
            key=lambda row: float(row[12]),
            reverse=True,
        )

        people = []
        successful_poses = 0

        for detection in ranked[:self.max_persons]:

            if not np.all(np.isfinite(detection)):
                continue

            detection_index = len(people) + 1

            person_result = {
                "detection_index": detection_index,
                "detector_confidence": float(detection[12]),
                "pose_confidence": None,
                "pose_available": False,
                "bbox": None,
                "landmarks": [],
                "observable_landmarks": 0,
                "error": None,
                "head_region": self.head_estimator.estimate(
                    [], width, height
                ),
                "quality": self.quality_validator.evaluate([], None),
            }

            people.append(person_result)

            try:
                pose = self.pose_estimator.infer(
                    frame, detection.copy()
                )

            except (cv2.error, ValueError, OverflowError) as error:
                person_result["error"] = str(error)
                continue

            if pose is None:
                continue

            bbox, landmarks, _, _, _, confidence = pose

            landmarks = np.asarray(landmarks)
            bbox = np.asarray(bbox)

            if (
                landmarks.ndim != 2
                or landmarks.shape[0] < 33
                or landmarks.shape[1] < 5
                or bbox.shape != (2, 2)
                or not np.all(np.isfinite(bbox))
                or not np.isfinite(confidence)
            ):
                person_result["error"] = "Invalid pose output."
                continue

            records = []

            for index, name in enumerate(POSE_LANDMARK_NAMES):

                x, y, z, visibility, presence = map(
                    float, landmarks[index, :5]
                )

                finite = bool(np.all(np.isfinite(
                    [x, y, z, visibility, presence]
                )))

                inside_frame = (
                    finite
                    and 0 <= x < width
                    and 0 <= y < height
                )

                observable = (
                    inside_frame
                    and visibility >= self.landmark_threshold
                    and presence >= self.landmark_threshold
                )

                records.append({
                    "landmark_index": index,
                    "landmark_name": name,
                    "x": x if finite else None,
                    "y": y if finite else None,
                    "z": z if finite else None,
                    "visibility": visibility if finite else None,
                    "presence": presence if finite else None,
                    "inside_frame": bool(inside_frame),
                    "observable": bool(observable),
                })

            x1, y1 = bbox[0]
            x2, y2 = bbox[1]

            box = [
                int(np.clip(x1, 0, width - 1)),
                int(np.clip(y1, 0, height - 1)),
                int(np.clip(x2, 0, width - 1)),
                int(np.clip(y2, 0, height - 1)),
            ]

            visible_count = sum(
                record["observable"] for record in records
            )

            person_result.update({
                "pose_confidence": float(confidence),
                "pose_available": True,
                "bbox": box,
                "landmarks": records,
                "observable_landmarks": visible_count,
            })

            person_result["quality"] = (
                self.quality_validator.evaluate(
                    records,
                    float(confidence),
                )
            )

            person_result["head_region"] = (
                self.head_estimator.estimate(
                    records,
                    width,
                    height,
                )
            )

            successful_poses += 1


        self.person_tracker.update(people)

        for person in people:

            if person["pose_available"]:
                self._draw_person(annotated, person)

        summary = {
            "person_detected": total_detections > 0,
            "detected_persons": total_detections,
            "processed_persons": len(people),
            "successful_poses": successful_poses,
            "unprocessed_detections": total_detections - len(people),
            "total_observable_landmarks": sum(
                person["observable_landmarks"]
                for person in people
            ),
            "tracking_enabled": True,
            "tracking": self.person_tracker.summary(),
            "head_regions_available": sum(
                person["head_region"]["available"]
                for person in people
            ),
            "head_regions_unavailable": sum(
                not person["head_region"]["available"]
                for person in people
            ),
            "pose_quality_counts": {
                status: sum(
                    person["pose_available"]
                    and person["quality"]["quality_status"] == status
                    for person in people
                )
                for status in [
                    "valid",
                    "partial",
                    "review_required",
                ]
            },
            "pose_unavailable_count": sum(
                not person["pose_available"]
                for person in people
            ),
        }

        cv2.putText(
            annotated,
            f"Detections: {total_detections} | Poses: {successful_poses}",
            (15, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (255, 255, 255),
            2,
        )

        return annotated, people, summary

    @staticmethod
    def _draw_person(image, person):
        """Draw observable keypoints for one detected person."""

        x1, y1, x2, y2 = person["bbox"]

        records = person["landmarks"]

        quality = person["quality"]
        status = quality["quality_status"]

        color = {
            "valid": (255, 255, 0),
            "partial": (230, 230, 230),
            "review_required": (0, 165, 255),
        }.get(status, (180, 180, 180))

        cv2.rectangle(
            image,
            (x1, y1),
            (x2, y2),
            color,
            2,
        )

        for start_index, end_index in POSE_CONNECTIONS:

            start = records[start_index]
            end = records[end_index]

            if start["observable"] and end["observable"]:

                p1 = (
                    int(round(start["x"])),
                    int(round(start["y"])),
                )

                p2 = (
                    int(round(end["x"])),
                    int(round(end["y"])),
                )

                cv2.line(image, p1, p2, color, 2)

        for record in records:

            if record["observable"]:

                point = (
                    int(round(record["x"])),
                    int(round(record["y"])),
                )

                cv2.circle(image, point, 3, (0, 255, 0), -1)

        track_id = person.get("track_id")

        if track_id is not None:

            box = np.asarray(
                person["bbox"]
            ).reshape(4)

            tx = max(0, int(box[0]))
            ty = max(18, int(box[1]) + 20)

            track_label = f"ID {track_id:03d}"

            if not person["track_confirmed"]:
                track_label += " (tentative)"

            cv2.putText(
                image,
                track_label,
                (tx, ty),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )

        head = person["head_region"]

        if head["available"]:

            center = tuple(head["center"])
            axes = tuple(head["axes"])

            cv2.ellipse(
                image,
                center,
                axes,
                head["angle"],
                0,
                360,
                (255, 200, 0),
                2,
                cv2.LINE_AA,
            )

        label = (
            f"Detection {person['detection_index']} | "
            f"{person['observable_landmarks']}/33 | "
            f"{status}"
        )

        cv2.putText(
            image,
            label,
            (x1, max(20, y1 - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 180, 0),
            1,
            cv2.LINE_AA,
        )
