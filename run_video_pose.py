
from pathlib import Path

from src.analytics.video_pose_processor import process_video


ROOT = Path(__file__).resolve().parent

INPUT_VIDEO = (
    ROOT / "data" / "samples" / "pose_pipeline_test_video.mp4"
)

PERSON_MODEL = (
    ROOT / "models" / "person_detection_mediapipe_2023mar.onnx"
)

POSE_MODEL = (
    ROOT / "models" / "pose_estimation_mediapipe_2023mar.onnx"
)

OUTPUT_VIDEO = (
    ROOT / "outputs" / "clips" / "pose_pipeline_test_annotated.mp4"
)

LANDMARK_CSV = (
    ROOT / "outputs" / "reports" / "video_pose_landmarks.csv"
)

FRAME_SUMMARY_CSV = (
    ROOT / "outputs" / "reports" / "video_pose_frame_summary.csv"
)


result = process_video(
    input_video=INPUT_VIDEO,
    person_model=PERSON_MODEL,
    pose_model=POSE_MODEL,
    output_video=OUTPUT_VIDEO,
    landmark_csv=LANDMARK_CSV,
    frame_summary_csv=FRAME_SUMMARY_CSV,
)

assert result["processed_frames"] == 90
assert result["landmark_records"] == 90 * 33

print("\n[PASS] Saved-video pose processing test completed.")
