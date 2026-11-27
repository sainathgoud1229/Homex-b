from pathlib import Path

from src.analytics.video_pose_processor import process_video

ROOT = Path(__file__).resolve().parent

INPUT_VIDEO = ROOT / "data" / "samples" / "real_arm_movement_01.mp4"

PERSON_MODEL = ROOT / "models" / "person_detection_mediapipe_2023mar.onnx"
POSE_MODEL = ROOT / "models" / "pose_estimation_mediapipe_2023mar.onnx"

OUTPUT_VIDEO = ROOT / "outputs" / "clips" / "real_arm_movement_01_annotated.mp4"
LANDMARK_CSV = ROOT / "outputs" / "reports" / "real_arm_movement_01_landmarks.csv"
FRAME_SUMMARY_CSV = ROOT / "outputs" / "reports" / "real_arm_movement_01_frame_summary.csv"

EXPECTED_FRAMES = 3618

result = process_video(
    input_video=INPUT_VIDEO,
    person_model=PERSON_MODEL,
    pose_model=POSE_MODEL,
    output_video=OUTPUT_VIDEO,
    landmark_csv=LANDMARK_CSV,
    frame_summary_csv=FRAME_SUMMARY_CSV,
    session_id="S-REAL-ARM-001",
    inference_width=1280,
    max_frames=None,
)

assert result["processed_frames"] == EXPECTED_FRAMES
assert result["landmark_records"] == EXPECTED_FRAMES * 33

print("\n[PASS] Full real-video processing completed.")
