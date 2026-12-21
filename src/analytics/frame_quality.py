"""Experimental scene-level checks on unannotated BGR frames. No pixels retained."""
import numpy as np

BLOCKED = frozenset(("near_black", "flat_image"))


def scene_flag(image):
    # A sparse grid with adjacent-pixel pairs limits cost on high-resolution clips.
    h, w = image.shape[:2]
    if h < 2 or w < 2:
        return "flat_image"
    dy, dx = max(1, h // 90), max(1, w // 160)
    def grey(y, x):
        return image[y:h-1+y:dy, x:w-1+x:dx, :3].astype(np.float32) @ np.array(
            [0.114, 0.587, 0.299], dtype=np.float32)
    pixels = grey(0, 0)
    if pixels.max() < 12:
        return "near_black"
    if pixels.std() < 1.5 and np.ptp(pixels) < 8:
        return "flat_image"
    if pixels.mean() < 38:
        return "dim_scene"
    detail = np.maximum(abs(grey(0, 1)-pixels), abs(grey(1, 0)-pixels))
    if (detail > 6).mean() < 0.01:
        return "low_detail"
    return None


def quality_spans(times, flags, fps):
    spans = []
    for i, reason in enumerate(flags):
        if not reason:
            continue
        start = times[i]
        # Never extend a live sample over an interruption.
        end = (i+1)/fps if fps else min(start+.25, times[min(i+1, len(times)-1)])
        if spans and spans[-1]["reason"] == reason and spans[-1]["end_seconds"] >= start:
            spans[-1]["end_seconds"] = end
            spans[-1]["frames"] += 1
        else:
            spans.append(dict(reason=reason, start_seconds=start, end_seconds=end, frames=1,
                              excluded=reason in BLOCKED or reason == "person_not_detected"))
    return spans
