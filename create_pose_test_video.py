
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parent

IMAGE_PATH = ROOT / "data" / "samples" / "pose_demo_full_body.jpg"
OUTPUT_PATH = ROOT / "data" / "samples" / "pose_pipeline_test_video.mp4"

FPS = 30
DURATION_SECONDS = 3
TOTAL_FRAMES = FPS * DURATION_SECONDS

image = cv2.imread(str(IMAGE_PATH))

if image is None:
    raise FileNotFoundError(f"Cannot read image: {IMAGE_PATH}")

height, width = image.shape[:2]

OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

fourcc = cv2.VideoWriter_fourcc(*"mp4v")
writer = cv2.VideoWriter(
    str(OUTPUT_PATH),
    fourcc,
    FPS,
    (width, height),
)

if not writer.isOpened():
    raise RuntimeError("Could not create the test video.")

try:
    for _ in range(TOTAL_FRAMES):
        writer.write(image)
finally:
    writer.release()

print("=" * 60)
print("POSE PIPELINE TEST VIDEO")
print("=" * 60)
print(f"Output: {OUTPUT_PATH}")
print(f"Resolution: {width} x {height}")
print(f"FPS: {FPS}")
print(f"Frames: {TOTAL_FRAMES}")
print(f"Duration: {DURATION_SECONDS} seconds")

assert OUTPUT_PATH.exists()
assert OUTPUT_PATH.stat().st_size > 0

print("[PASS] Test video created.")
