
from pathlib import Path

from src.input import VideoReader

PROJECT_ROOT = Path(__file__).resolve().parent
SAMPLES_DIR = PROJECT_ROOT / "data" / "samples"

VIDEO_CANDIDATES = [
    SAMPLES_DIR / "synthetic_motion_test.mp4",
    SAMPLES_DIR / "synthetic_motion_test.avi",
]

VIDEO_PATH = next(
    (path for path in VIDEO_CANDIDATES if path.exists()),
    None,
)

if VIDEO_PATH is None:
    raise FileNotFoundError(
        f"Synthetic test video not found in {SAMPLES_DIR}"
    )

print("=" * 60)
print("SAACHIVYA MEDICAL - VIDEO READER TEST")
print("=" * 60)

with VideoReader(str(VIDEO_PATH)) as reader:
    metadata = reader.get_metadata()

    print("\nVIDEO METADATA")
    for key, value in metadata.items():
        print(f"{key}: {value}")

    decoded_frames = 0

    while True:
        success, frame, timestamp = reader.read()

        if not success:
            break

        decoded_frames += 1

        if decoded_frames <= 3:
            print(
                f"Frame {timestamp['frame_index']}: "
                f"Time={timestamp['timestamp_seconds']:.3f}s, "
                f"Shape={frame.shape}"
            )

print(f"\nDecoded frames: {decoded_frames}")

assert decoded_frames > 0, "No video frames were decoded."

print("\n[PASS] Video reader test completed.")
