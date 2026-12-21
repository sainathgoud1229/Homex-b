"""Local movement candidates. Missing evidence splits tracks and body regions."""
from collections import defaultdict
import math
from statistics import median
import subprocess

import numpy as np

from src.analytics.frame_quality import BLOCKED, quality_spans
from src.analytics.slow_elbow import slow_elbow_reviews
from src.analytics.temporal_smoothing import TemporalSmoother
from src.events.repetition_detector import RepetitionDetector

REGIONS = ("left_wrist", "right_wrist", "left_elbow", "right_elbow", "torso",
           "left_knee", "right_knee", "left_ankle", "right_ankle")


def timestamp(value):
    seconds, ms = divmod(round(value * 1000), 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{ms:03}"


def source_clock_ok(source, fps, count):
    """Avoid claiming exact source timing when the encoded constant clock drifts."""
    try:
        lines = subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
            "frame=best_effort_timestamp_time", "-of", "csv=p=0", str(source)
        ], text=True, timeout=120).splitlines()
        times = [float(line.split(",")[0]) for line in lines if line.strip(", ")]
        return len(times) == count and count > 0 and all(
            math.isfinite(t) and abs(t-times[0]-i/fps) <= .0011
            and (not i or t > times[i-1]) for i, t in enumerate(times))
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def merge(spans):
    result = []
    for a, b in sorted(spans):
        if result and a <= result[-1][1]:
            result[-1][1] = max(b, result[-1][1])
        else:
            result.append([a, b])
    return result


def length(spans):
    return sum(b-a for a, b in merge(spans))


def relative_points(person):
    points = {p["landmark_name"]: (p["x"], p["y"]) for p in person["landmarks"]
              if p["observable"] and all(isinstance(p.get(k), (int, float))
                                         and math.isfinite(p[k]) for k in ("x", "y"))}
    left, right = points.get("left_shoulder"), points.get("right_shoulder")
    if left is None or right is None or (width := math.dist(left, right)) < 10:
        return {}
    if "left_hip" in points and "right_hip" in points:
        points["torso"] = tuple((x+y)/2 for x, y in zip(points["left_hip"], points["right_hip"]))
    return {name: tuple((v-(x+y)/2)/width for v, x, y in zip(points[name], left, right))
            for name in REGIONS if name in points}


class MovementSession:
    def __init__(self, session, fps=None):
        self.session = session
        self.fps = fps
        self.times = []
        self.samples = {}
        self.scene_flags = []

    def add(self, seconds, people, *, scene=None, detections=None):
        if not math.isfinite(seconds) or seconds < 0 or (self.times and seconds <= self.times[-1]):
            raise ValueError("Invalid movement clock")
        index = len(self.times)
        self.times.append(seconds)
        if detections == 0 and scene not in BLOCKED:
            scene = "person_not_detected"
        self.scene_flags.append(scene)
        if scene in BLOCKED or scene == "person_not_detected":
            return
        seen = set()
        for person in people:
            tid = person.get("track_id")
            if tid is None:
                continue
            if tid in seen:
                raise ValueError("Duplicate track in frame")
            seen.add(tid)
            by_region = self.samples.setdefault(tid, defaultdict(list))
            if (not person["track_confirmed"] or not person["pose_available"]
                    or person["quality"]["quality_status"] not in ("valid", "partial")):
                continue
            for name, (x, y) in relative_points(person).items():
                by_region[name].append((index, seconds, x, y))

    def report(self, clock_ok=True):
        duration = len(self.times)/self.fps if self.fps else (self.times[-1] if self.times else 0)
        out = dict(session_id=self.session, duration_seconds=duration, frames=len(self.times),
                   clock="source_verified" if self.fps else "live_elapsed",
                   tracks=[], identity_verified=False, review_required=True)
        if not clock_ok:
            out.update(clock="unverified", warning="Source timestamps differ from playback or could not be verified. Repetition analysis withheld.")
            return out
        scene_spans = quality_spans(self.times, self.scene_flags, self.fps)
        out["scene_quality"] = dict(method="scene_grid_v1", intervals=scene_spans)
        for tid, regions in sorted(self.samples.items()):
            events, periods, coverage = [], [], {}
            for name in REGIONS:
                samples = regions.get(name, [])
                spans = []
                for run in self._runs(samples):
                    usable, candidates = self._analyse(tid, name, run)
                    spans.extend(usable)
                    events.extend(candidates)
                coverage[name] = dict(observed_frames=len(samples), analysable_seconds=length(spans),
                                      intervals=spans, event_count=sum(e["body_region"] == name for e in events))
                periods.extend(spans)
            events.sort(key=lambda e: (e["start_seconds"], e["body_region"]))
            occupied = length((e["start_seconds"], e["end_seconds"]) for e in events)
            usable = length(periods)
            reviews = slow_elbow_reviews(regions, self.session, tid, self.fps)
            # The experimental detector can bridge short gaps. Never bridge excluded scenes.
            def reasons(event):
                return {s["reason"] for s in scene_spans if s["start_seconds"] <= event["end_seconds"]
                        and s["end_seconds"] > event["start_seconds"]}
            reviews = [e for e in reviews if not reasons(e).intersection(BLOCKED | {"person_not_detected"})]
            for event in events + reviews:
                flags = reasons(event)
                if flags:
                    event.update(scene_flags=sorted(flags), review_required=True,
                                 signal_confidence_label=event["confidence_label"],
                                 confidence_label="Low", observability_status="partial")
            for item in reviews:
                item.update(start_time=timestamp(item["start_seconds"]),
                            end_time=timestamp(item["end_seconds"]))
            out["tracks"].append(dict(
                slow_elbow_reviews=reviews,
                track_id=tid, events=events, regions=coverage, analysable_intervals=merge(periods),
                analysable_seconds=usable, unavailable_seconds=max(0, duration-usable),
                candidate_count=len(events), occupied_seconds=occupied,
                events_per_minute=60*len(events)/usable if usable else None))
        return out

    def _runs(self, rows):
        start = 0
        limit = 1.5/self.fps if self.fps else .25
        for i in range(1, len(rows)):
            if rows[i][0] != rows[i-1][0]+1 or rows[i][1]-rows[i-1][1] > limit:
                yield rows[start:i]
                start = i
        if rows:
            yield rows[start:]

    def _analyse(self, tid, name, run):
        if len(run) < 5 or run[-1][1]-run[0][1] < 3:
            return [], []
        idx, times, xs, ys = zip(*run)
        if self.fps:
            fps = self.fps
        else:
            # Resample inside this continuous visible run only. Do not bridge gaps.
            step = median(np.diff(times))
            if max(np.diff(times)) > 2.5*step:
                cut = int(np.argmax(np.diff(times)))+1
                left, right = self._analyse(tid, name, run[:cut]), self._analyse(tid, name, run[cut:])
                return left[0]+right[0], left[1]+right[1]
            fps = (len(times)-1)/(times[-1]-times[0])
            grid = np.linspace(times[0], times[-1], len(times))
            xs, ys = np.interp(grid, times, xs), np.interp(grid, times, ys)
            times = grid.tolist()
        if fps < 4:
            return [], []
        rows = [dict(session_id=self.session, track_id=tid, track_confirmed=True,
                     frame_index=i, timestamp_seconds=t, landmark_name=name,
                     segment_id=f"{self.session}-{tid}-{name}-{idx[0]}",
                     body_reference_available=True, normalized_x=x, normalized_y=y)
                for i, t, x, y in zip(idx, times, xs, ys)]
        signals, _, _ = TemporalSmoother(fps, window_size=3 if fps < 15 else 5).smooth(rows)
        detector = RepetitionDetector(fps, landmarks=(name,), max_frequency=min(5., .44*fps))
        events, stats = detector.detect(signals, self.session)
        if not stats["continuous_windows"]:
            return [], []
        supported = [r["timestamp_seconds"] for r in signals if r["smoothing_available"]]
        for event in events:
            score = event["confidence"]
            event.update(event_id=event["candidate_id"], body_region=name,
                         movement_description="Candidate repeated " + name.replace("_", " ") + " movement",
                         start_time=timestamp(event["start_seconds"]), end_time=timestamp(event["end_seconds"]),
                         confidence_label="High" if score >= 80 else "Medium" if score >= 60 else "Low",
                         observability_status="observable", evidence_seconds=event["start_seconds"])
            if not self.fps:
                # Interpolated grid indices are not camera frame indices.
                event.pop("start_frame")
                event.pop("end_frame")
        return [[supported[0], supported[-1]]], events
