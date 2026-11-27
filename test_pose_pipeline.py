
from pathlib import Path

import cv2
import pandas as pd

from src.vision.pose_pipeline import PosePipeline


ROOT = Path(__file__).resolve().parent

PERSON_MODEL = ROOT / "models" / "person_detection_mediapipe_2023mar.onnx"
POSE_MODEL = ROOT / "models" / "pose_estimation_mediapipe_2023mar.onnx"
INPUT_IMAGE = ROOT / "data" / "samples" / "pose_demo_full_body.jpg"

OUTPUT_IMAGE = ROOT / "outputs" / "reports" / "pose_pipeline_demo.jpg"
OUTPUT_CSV = ROOT / "outputs" / "reports" / "pose_pipeline_demo_landmarks.csv"


print("=" * 65)
print("SAACHIVYA MEDICAL - REAL POSE PIPELINE TEST")
print("=" * 65)

if not INPUT_IMAGE.is_file():
    raise FileNotFoundError(f"Input image not found: {INPUT_IMAGE}")

frame = cv2.imread(str(INPUT_IMAGE))

if frame is None:
    raise RuntimeError("OpenCV could not read the input image.")

print(f"\nInput image: {INPUT_IMAGE.name}")
print(f"Image dimensions: {frame.shape[1]} x {frame.shape[0]}")

pipeline = PosePipeline(
    person_model_path=PERSON_MODEL,
    pose_model_path=POSE_MODEL,
)

annotated, landmarks, summary = pipeline.process_frame(frame)

print("\nPOSE SUMMARY")
for key, value in summary.items():
    print(f"{key}: {value}")

print(f"\nLandmark records: {len(landmarks)}")

if landmarks:
    dataframe = pd.DataFrame(landmarks)

    print("\nFIRST FIVE LANDMARKS")
    print(dataframe.head().to_string(index=False))

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)

    dataframe.to_csv(OUTPUT_CSV, index=False)

    print(f"\nLandmark CSV saved: {OUTPUT_CSV}")

cv2.imwrite(str(OUTPUT_IMAGE), annotated)

print(f"Annotated image saved: {OUTPUT_IMAGE}")

assert summary["person_detected"], "Person was not detected."
assert len(landmarks) == 33, "Expected exactly 33 standard landmarks."
assert summary["pose_confidence"] is not None
assert OUTPUT_IMAGE.exists()

print("\n[PASS] Real-image pose pipeline test completed.")
