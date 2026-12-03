
"""Video input utilities for saved videos and laptop cameras."""

import cv2


class VideoReader:
    """Read frames and metadata from a video file or camera."""

    def __init__(self, source=0):
        self.source = source
        self.capture = None
        self.is_open = False

    def open(self):
        self.capture = cv2.VideoCapture(self.source)

        if not self.capture.isOpened():
            self.capture.release()
            self.capture = None
            raise RuntimeError(f"Unable to open video source: {self.source}")

        self.is_open = True

    def get_metadata(self):
        if not self.is_open or self.capture is None:
            raise RuntimeError("Video source is not open.")

        fps = float(self.capture.get(cv2.CAP_PROP_FPS))
        width = int(self.capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(self.capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        frame_count = int(self.capture.get(cv2.CAP_PROP_FRAME_COUNT))

        return {
            "source": str(self.source),
            "fps": fps,
            "width": width,
            "height": height,
            "frame_count": frame_count,
            "duration_seconds": (
                frame_count / fps if fps > 0 and frame_count > 0 else None
            ),
        }

    def read(self):
        if not self.is_open or self.capture is None:
            raise RuntimeError("Video source is not open.")

        success, frame = self.capture.read()

        if not success:
            return False, None, None

        frame_index = int(
            self.capture.get(cv2.CAP_PROP_POS_FRAMES)
        ) - 1

        timestamp_ms = float(
            self.capture.get(cv2.CAP_PROP_POS_MSEC)
        )

        fps = float(self.capture.get(cv2.CAP_PROP_FPS))

        timestamp_seconds = (
            timestamp_ms / 1000.0
            if timestamp_ms > 0
            else frame_index / fps if fps > 0 else None
        )

        return True, frame, {
            "frame_index": frame_index,
            "timestamp_seconds": timestamp_seconds,
        }

    def release(self):
        if self.capture is not None:
            self.capture.release()
            self.capture = None

        self.is_open = False

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.release()
        return False
