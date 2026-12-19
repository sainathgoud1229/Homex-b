"""Run person detection and pose estimation on a saved video."""

from pathlib import Path
import time

import cv2
import pandas as pd

from src.input import VideoReader
from src.vision.pose_pipeline import (
    PosePipeline,
    BODY_LANDMARK_INDICES,
)
from src.analytics.posture_estimator import PostureEstimator, upload_posture_status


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


def format_timestamp(seconds):
    """Format seconds as HH:MM:SS.mmm."""
    total_ms = max(0, round(seconds * 1000))
    hours = total_ms // 3_600_000
    minutes = (total_ms % 3_600_000) // 60_000
    remaining_ms = total_ms % 60_000
    secs = remaining_ms // 1000
    milliseconds = remaining_ms % 1000

    return f"{hours:02}:{minutes:02}:{secs:02}.{milliseconds:03}"


def _resize_for_inference(frame, inference_width):
    """Resize a frame while preserving its aspect ratio."""
    original_height, original_width = frame.shape[:2]

    if inference_width is None or original_width <= inference_width:
        return frame, 1.0, 1.0

    scale = inference_width / original_width
    resized_width = int(round(original_width * scale))
    resized_height = int(round(original_height * scale))

    resized = cv2.resize(
        frame,
        (resized_width, resized_height),
        interpolation=cv2.INTER_AREA,
    )

    return (
        resized,
        original_width / resized_width,
        original_height / resized_height,
    )


def _build_landmark_rows(
    landmarks,
    session_id,
    frame_index,
    timestamp,
    timestamp_seconds,
    scale_x,
    scale_y,
):
    """Create 22 body landmark rows; preserve unknown values as unknown."""
    landmark_lookup = {}

    for landmark in landmarks:
        index = int(landmark["landmark_index"])
        if index in BODY_LANDMARK_INDICES:
            landmark_lookup[index] = landmark

    rows = []

    for index in sorted(BODY_LANDMARK_INDICES):
        landmark_name = POSE_LANDMARK_NAMES[index]
        landmark = landmark_lookup.get(index)

        base = {
            "session_id": session_id,
            "frame_index": frame_index,
            "timestamp": timestamp,
            "timestamp_seconds": timestamp_seconds,
            "landmark_index": index,
            "landmark_name": landmark_name,
        }

        # No landmark prediction means its position is unknown.
        if landmark is None:
            rows.append({
                **base,
                "x": None,
                "y": None,
                "z": None,
                "visibility": None,
                "presence": None,
                "inside_frame": None,
                "observable": None,
            })
            continue

        x = landmark.get("x")
        y = landmark.get("y")

        if x is not None:
            x = float(x) * scale_x
        if y is not None:
            y = float(y) * scale_y

        rows.append({
            **base,
            "x": x,
            "y": y,
            "z": landmark.get("z"),
            "visibility": landmark.get("visibility"),
            "presence": landmark.get("presence"),
            "inside_frame": landmark.get("inside_frame"),
            "observable": landmark.get("observable"),
        })

    return rows


def _count_observable_body_landmarks(landmarks):
    return sum(
        bool(record.get("observable", False))
        for record in landmarks
        if int(record["landmark_index"]) in BODY_LANDMARK_INDICES
    )


def _get_observability_status(person_detected, landmarks, summary):
    """Classify frame-level tracking availability without guessing."""
    if not person_detected:
        return "Person not detected"

    if not landmarks or summary.get("pose_confidence") is None:
        return "Pose unavailable"

    observable_count = _count_observable_body_landmarks(
        landmarks
    )

    if observable_count >= len(BODY_LANDMARK_INDICES):
        return "Observable"

    if observable_count > 0:
        return "Partial"

    return "Not observable"


def process_video(
    input_video,
    person_model,
    pose_model,
    output_video,
    landmark_csv,
    frame_summary_csv,
    session_id="S-POSE-TEST-001",
    inference_width=1280,
    max_frames=None,
):
    """
    Process a saved video and export annotated video and CSV reports.

    max_frames=None processes the complete source video.
    """

    input_video = Path(input_video)
    output_video = Path(output_video)
    landmark_csv = Path(landmark_csv)
    frame_summary_csv = Path(frame_summary_csv)

    if not input_video.is_file():
        raise FileNotFoundError(f"Input video not found: {input_video}")

    if inference_width is not None and inference_width <= 0:
        raise ValueError("inference_width must be positive or None.")

    if max_frames is not None and max_frames <= 0:
        raise ValueError("max_frames must be positive or None.")

    output_video.parent.mkdir(parents=True, exist_ok=True)
    landmark_csv.parent.mkdir(parents=True, exist_ok=True)
    frame_summary_csv.parent.mkdir(parents=True, exist_ok=True)

    pipeline = PosePipeline(
        person_model_path=person_model,
        pose_model_path=pose_model,
    )

    posture_estimator = PostureEstimator()

    landmark_rows = []
    frame_rows = []
    writer = None
    processed_frames = 0
    total_inference_seconds = 0.0
    processing_start = time.perf_counter()

    try:
        with VideoReader(str(input_video)) as reader:
            metadata = reader.get_metadata()

            fps = metadata["fps"]
            source_width = metadata["width"]
            source_height = metadata["height"]

            if fps <= 0 or source_width <= 0 or source_height <= 0:
                raise RuntimeError(f"Invalid video metadata: {metadata}")

            print("=" * 65)
            print("VIDEO POSE PROCESSING")
            print("=" * 65)
            print("Input:", input_video)
            print("Source metadata:", metadata)
            print("Inference width:", inference_width)
            print("Frame limit:", max_frames or "Full video")

            while True:
                if max_frames is not None and processed_frames >= max_frames:
                    break

                success, frame, timing = reader.read()
                if not success:
                    break

                frame_index = timing["frame_index"]
                timestamp_seconds = timing.get("timestamp_seconds")

                if timestamp_seconds is None or timestamp_seconds < 0:
                    timestamp_seconds = frame_index / fps

                timestamp = format_timestamp(timestamp_seconds)

                inference_frame, scale_x, scale_y = (
                    _resize_for_inference(frame, inference_width)
                )

                inference_height, actual_width = inference_frame.shape[:2]

                if writer is None:
                    output_width = actual_width
                    output_height = inference_height

                    if output_width % 2:
                        output_width -= 1
                    if output_height % 2:
                        output_height -= 1

                    writer = cv2.VideoWriter(
                        str(output_video),
                        cv2.VideoWriter_fourcc(*"mp4v"),
                        fps,
                        (output_width, output_height),
                    )

                    if not writer.isOpened():
                        raise RuntimeError(
                            f"Could not create output video: {output_video}"
                        )

                inference_start = time.perf_counter()

                annotated, landmarks, summary = pipeline.process_frame(
                    inference_frame
                )

                inference_seconds = (
                    time.perf_counter() - inference_start
                )
                total_inference_seconds += inference_seconds

                person_detected = bool(
                    summary.get("person_detected", False)
                )

                observable_count = (
                    _count_observable_body_landmarks(landmarks)
                )

                observability_status = _get_observability_status(
                    person_detected,
                    landmarks,
                    summary,
                )

                if (
                    annotated.shape[1] != output_width
                    or annotated.shape[0] != output_height
                ):
                    annotated = cv2.resize(
                        annotated,
                        (output_width, output_height),
                        interpolation=cv2.INTER_AREA,
                    )

                cv2.putText(
                    annotated,
                    timestamp,
                    (15, output_height - 15),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2,
                )

                # Estimate posture from observable landmarks.
                posture = posture_estimator.estimate(landmarks)

                upload_status = upload_posture_status(
                    posture["hand_raise_status"], posture["left_arm"], posture["right_arm"]
                )
                posture_label = upload_status.replace("_", " ").title()

                cv2.putText(
                    annotated,
                    f"Posture: {posture_label}",
                    (15, max(25, output_height - 45)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (0, 255, 255),
                    2,
                    cv2.LINE_AA,
                )

                writer.write(annotated)

                frame_rows.append({
                    "session_id": session_id,
                    "frame_index": frame_index,
                    "timestamp": timestamp,
                    "timestamp_seconds": timestamp_seconds,
                    "person_detected": person_detected,
                    "detector_confidence": summary.get(
                        "detector_confidence"
                    ),
                    "pose_confidence": summary.get("pose_confidence"),
                    "observable_landmark_count": observable_count,
                    "observability_status": observability_status,
                    "inference_seconds": inference_seconds,
                    "left_arm": posture["left_arm"],
                    "right_arm": posture["right_arm"],
                    "hand_raise_status": upload_status,
                    "left_arm_direction": posture["left_arm_direction"],
                    "right_arm_direction": posture["right_arm_direction"],
                    "posture_analysis_available": posture["analysis_available"],
                    "posture_method": "rule_based_2d",
                })

                landmark_rows.extend(
                    _build_landmark_rows(
                        landmarks=landmarks,
                        session_id=session_id,
                        frame_index=frame_index,
                        timestamp=timestamp,
                        timestamp_seconds=timestamp_seconds,
                        scale_x=scale_x,
                        scale_y=scale_y,
                    )
                )

                processed_frames += 1

                if processed_frames % 10 == 0:
                    elapsed = time.perf_counter() - processing_start
                    speed = processed_frames / elapsed

                    print(
                        f"Processed {processed_frames} frames | "
                        f"Elapsed: {elapsed:.1f}s | "
                        f"Processing speed: {speed:.2f} FPS"
                    )

    finally:
        if writer is not None:
            writer.release()

    elapsed_seconds = time.perf_counter() - processing_start

    if processed_frames == 0:
        raise RuntimeError("No video frames were processed.")

    landmark_columns = [
        "session_id",
        "frame_index",
        "timestamp",
        "timestamp_seconds",
        "landmark_index",
        "landmark_name",
        "x",
        "y",
        "z",
        "visibility",
        "presence",
        "inside_frame",
        "observable",
    ]

    frame_columns = [
        "session_id",
        "frame_index",
        "timestamp",
        "timestamp_seconds",
        "person_detected",
        "detector_confidence",
        "pose_confidence",
        "observable_landmark_count",
        "observability_status",
        "inference_seconds",
        "left_arm",
        "right_arm",
        "hand_raise_status",
        "left_arm_direction",
        "right_arm_direction",
        "posture_analysis_available",
        "posture_method",
    ]

    pd.DataFrame(
        landmark_rows,
        columns=landmark_columns,
    ).to_csv(landmark_csv, index=False)

    pd.DataFrame(
        frame_rows,
        columns=frame_columns,
    ).to_csv(frame_summary_csv, index=False)

    processing_fps = (
        processed_frames / elapsed_seconds
        if elapsed_seconds > 0 else 0.0
    )

    average_inference_seconds = (
        total_inference_seconds / processed_frames
    )

    print("\n" + "=" * 65)
    print("PROCESSING SUMMARY")
    print("=" * 65)
    print(f"Frames processed: {processed_frames}")
    print(f"Landmark records: {len(landmark_rows)}")
    print(f"Elapsed time: {elapsed_seconds:.2f} seconds")
    print(f"Processing speed: {processing_fps:.2f} FPS")
    print(
        "Average inference time per frame: "
        f"{average_inference_seconds:.4f} seconds"
    )
    print(f"Annotated video: {output_video}")
    print(f"Landmark CSV: {landmark_csv}")
    print(f"Frame summary CSV: {frame_summary_csv}")

    return {
        "processed_frames": processed_frames,
        "landmark_records": len(landmark_rows),
        "elapsed_seconds": elapsed_seconds,
        "processing_fps": processing_fps,
        "average_inference_seconds": average_inference_seconds,
        "output_video": str(output_video),
        "landmark_csv": str(landmark_csv),
        "frame_summary_csv": str(frame_summary_csv),
    }
