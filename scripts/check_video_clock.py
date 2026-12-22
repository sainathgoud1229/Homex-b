"""Verify source timing without running pose inference."""
import argparse
import time
from src.analytics.session_movement import check_source_clock


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("count", type=int, help="Previously decoded frame count")
    args = parser.parse_args()
    import cv2
    capture = cv2.VideoCapture(args.source)
    try:
        if not capture.isOpened():
            raise SystemExit("Cannot open input video")
        fps = capture.get(cv2.CAP_PROP_FPS)
    finally:
        capture.release()
    print(f"Checking {args.count} frames at {fps:.12f} FPS. No pose inference.", flush=True)
    start = time.monotonic()
    ok, detail = check_source_clock(args.source, fps, args.count)
    print(f"ffprobe elapsed {time.monotonic()-start:.1f}s | {detail}")
    if not ok:
        raise SystemExit("UNVERIFIED | Do not rerun pose analysis yet.")
    print("PASS | Source clock verified")


if __name__ == "__main__":
    main()
