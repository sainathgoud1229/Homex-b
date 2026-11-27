
from pathlib import Path

import cv2
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent

LANDMARK_FILE = ROOT / "outputs/reports/video_pose_landmarks.csv"
FRAME_FILE = ROOT / "outputs/reports/video_pose_frame_summary.csv"
VIDEO_FILE = ROOT / "outputs/clips/pose_pipeline_test_annotated.mp4"

print("=" * 65)
print("SAACHIVYA MEDICAL - VIDEO POSE OUTPUT VALIDATION")
print("=" * 65)

for path in [LANDMARK_FILE, FRAME_FILE, VIDEO_FILE]:
    assert path.is_file(), f"Missing output: {path}"
    assert path.stat().st_size > 0, f"Empty output: {path}"
    print(f"[PASS] Found: {path.name}")

landmarks = pd.read_csv(LANDMARK_FILE)
frames = pd.read_csv(FRAME_FILE)

# Frame and landmark counts
unique_frames = frames["frame_index"].nunique()
unique_landmark_frames = landmarks["frame_index"].nunique()

assert len(frames) == 90, f"Expected 90 frame records, got {len(frames)}"
assert len(landmarks) == 2970, (
    f"Expected 2970 landmark records, got {len(landmarks)}"
)
assert unique_frames == 90
assert unique_landmark_frames == 90

# Exactly 33 unique standard landmarks per frame
landmark_counts = landmarks.groupby("frame_index").size()

assert (landmark_counts == 33).all(), (
    "At least one frame does not contain exactly 33 landmarks."
)

assert landmarks.groupby("frame_index")["landmark_name"].nunique().eq(33).all()

# Timestamp validation
frame_times = frames.sort_values("frame_index")["timestamp_seconds"].to_numpy()

assert np.isfinite(frame_times).all()
assert np.all(np.diff(frame_times) > 0), "Timestamps are not increasing."

timestamp_differences = np.diff(frame_times)

# Check timing against nominal 30 FPS.
assert np.allclose(
    timestamp_differences,
    1 / 30,
    atol=0.002,
), "Frame timestamp intervals differ from the expected 30 FPS interval."

# Coordinate and confidence validation
coordinate_columns = ["x", "y", "z", "visibility", "presence"]

assert np.isfinite(landmarks[coordinate_columns].to_numpy()).all()

assert landmarks["visibility"].between(0, 1).all()
assert landmarks["presence"].between(0, 1).all()

# Validate video metadata
capture = cv2.VideoCapture(str(VIDEO_FILE))

assert capture.isOpened(), "Annotated video cannot be opened."

video_fps = capture.get(cv2.CAP_PROP_FPS)
video_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
video_width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
video_height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))

capture.release()

assert video_frames == 90
assert np.isclose(video_fps, 30.0, atol=0.1)
assert video_width == 1080
assert video_height == 1620

print("\nVALIDATION SUMMARY")
print(f"Frame records: {len(frames)}")
print(f"Landmark records: {len(landmarks)}")
print(f"Unique frames: {unique_frames}")
print(f"Landmarks per frame: {landmark_counts.min()}–{landmark_counts.max()}")
print(f"First timestamp: {frame_times[0]:.3f}s")
print(f"Last timestamp: {frame_times[-1]:.3f}s")
print(f"Mean frame interval: {timestamp_differences.mean():.6f}s")
print(f"Annotated video FPS: {video_fps}")
print(f"Annotated video dimensions: {video_width} x {video_height}")

print("\n[PASS] All video pose output checks completed.")
