"""Extract one session-local target's body trajectories from ordered frames."""
from collections import Counter
import math

from src.analytics.trajectory_segmenter import TrajectorySegmenter
from src.vision.target_selector import TargetPersonSelector


BODY = tuple(f"{side}_{joint}" for joint in
             ("shoulder", "elbow", "wrist", "hip", "knee", "ankle")
             for side in ("left", "right"))


def extract_target_trajectory(frames, *, session_id, track_id, fps):
    """Consume (frame_index, source_seconds, people) for every frame, starting at 0.

    Use an empty list when tracking is unavailable. Each invocation covers
    one session. Return retained samples, segments and a frame status timeline.
    """
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("Session ID required")
    selector = TargetPersonSelector()
    target = selector.select(track_id)
    segmenter = TrajectorySegmenter(fps)
    timeline = []
    counts = Counter()

    def samples():
        previous = -1
        for expected, (index, seconds, people) in enumerate(frames):
            if type(index) is not int or index != expected:
                raise ValueError("Supply every frame in order starting at zero")
            if not math.isfinite(seconds) or seconds < 0 or seconds <= previous:
                raise ValueError("Invalid or non-increasing timestamp")
            previous = seconds
            people = list(people)
            for person in people:
                if person.get("session_id", session_id) != session_id:
                    raise ValueError("Session mismatch")
            result = selector.select_frame(people)
            state = result["target_status"]
            counts[state] += 1
            visible = []
            timeline.append(dict(frame_index=index, timestamp_seconds=seconds,
                                 target_status=state, observable_landmarks=visible))
            if not result["analysis_available"]:
                continue
            person = result["observation"]
            quality = person.get("quality_status") or person.get("quality", {}).get("quality_status")
            seen = set()
            for point in person["landmarks"]:
                name = point["landmark_name"]
                if name not in BODY:
                    continue
                if name in seen:
                    raise ValueError("Duplicate body landmark")
                seen.add(name)
                if (point.get("session_id", session_id) != session_id or
                        point.get("track_id", target) != target):
                    raise ValueError("Landmark identity mismatch")
                if not selector.is_true(point.get("observable")):
                    continue
                x, y = point.get("x"), point.get("y")
                if not all(isinstance(v, (float, int)) and math.isfinite(v) for v in (x, y)):
                    continue
                visible.append(name)
                yield dict(session_id=session_id, frame_index=index,
                           timestamp_seconds=seconds, track_id=target,
                           track_confirmed=True, quality_status=quality,
                           landmark_name=name, observable=True, x=x, y=y)

    rows, segments, summary = segmenter.segment(samples())
    for row in rows + segments:
        row["session_id"] = session_id
        row["segment_id"] = f"{session_id}:{row['segment_id']}"
    summary.update(session_id=session_id, track_id=target, frames=len(timeline),
                   target_status_counts=dict(counts))
    return rows, segments, timeline, summary
