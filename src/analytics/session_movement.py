"""Local movement candidates. Missing evidence splits tracks and body regions."""
from collections import Counter, defaultdict
import json
import logging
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


def check_source_clock(source, fps, count):
    """Return (verified, detail) for decoded video timestamps relative to frame 0."""
    if count <= 0 or not math.isfinite(fps) or fps <= 0:
        return False, "Invalid frame count or playback rate"
    try:
        output = subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
            "frame=best_effort_timestamp_time", "-of", "json", str(source)
        ], text=True, timeout=360)
        frames = json.loads(output)["frames"]
        if not isinstance(frames, list):
            return False, "Invalid ffprobe frame list"
        if len(frames) != count:
            return False, f"ffprobe decoded {len(frames)} frames, expected {count}"
        times = [float(row["best_effort_timestamp_time"]) for row in frames]
    except subprocess.TimeoutExpired:
        return False, "ffprobe timed out after 360 seconds"
    except subprocess.CalledProcessError as exc:
        return False, f"ffprobe exited with status {exc.returncode}"
    except OSError as exc:
        return False, f"Cannot run ffprobe ({type(exc).__name__})"
    except (KeyError, ValueError, TypeError, OverflowError):
        return False, "Missing or malformed frame timestamp"
    for i, t in enumerate(times):
        if not math.isfinite(t) or (i and t <= times[i-1]):
            return False, f"Invalid or non-increasing timestamp at frame {i}"
    drift, index = max((abs(t-times[0]-i/fps), i) for i, t in enumerate(times))
    return drift <= .0011, f"Maximum drift {drift*1000:.6f} ms at frame {index} (limit 1.1 ms)"


def source_clock_ok(source, fps, count):
    ok, detail = check_source_clock(source, fps, count)
    if not ok:
        logging.getLogger(__name__).warning("Video clock unverified: %s", detail)
    return ok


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
        self.pose_outcomes = Counter()
        self.visibility_flags = defaultdict(list)

    def add(self, seconds, people, *, scene=None, detections=None):
        if not math.isfinite(seconds) or seconds < 0 or (self.times and seconds <= self.times[-1]):
            raise ValueError("Invalid movement clock")
        # Reject duplicate assignments before changing the clock, audit or samples.
        if detections != 0 and scene not in BLOCKED and scene != "person_not_detected":
            people = tuple(people)
            seen = set()
            for person in people:
                tid = person.get("track_id")
                if tid is None:
                    continue
                if tid in seen:
                    raise ValueError("Duplicate track in frame")
                seen.add(tid)
        index = len(self.times)
        self.times.append(seconds)
        if detections == 0 and scene not in BLOCKED:
            scene = "person_not_detected"
        self.scene_flags.append(scene)
        if scene in BLOCKED or scene == "person_not_detected":
            return
        for person in people:
            # Count each processed person once, after scene exclusions.
            tid = person.get("track_id")
            if not person.get("pose_available"):
                outcome = "pose_missing"
            elif (person.get("quality") or {}).get("quality_status") not in ("valid", "partial"):
                outcome = "quality_rejected"
            elif tid is None:
                outcome = "unassigned"
            elif not person.get("track_confirmed"):
                outcome = "awaiting_confirmation"
            else:
                outcome = "confirmed"
            if tid is None:
                self.pose_outcomes[outcome] += 1
                continue
            by_region = self.samples.setdefault(tid, defaultdict(list))
            if outcome != "confirmed":
                self.pose_outcomes[outcome] += 1
                continue
            # Low visibility alone cannot establish the cause of a missing point.
            # Store only hints for a human to inspect, never substitute a position.
            for mark in person["landmarks"]:
                name = mark["landmark_name"]
                if name not in REGIONS or mark["observable"]:
                    continue
                if mark.get("inside_frame") is False and mark.get("presence") is not None:
                    reason = "outside_frame"
                elif (mark.get("inside_frame") and (mark.get("presence") or 0) >= .5
                      and mark.get("visibility") is not None and mark["visibility"] < .5):
                    reason = "possible_occlusion"
                else:
                    continue
                self.visibility_flags[tid, name].append((index, reason))
            points = relative_points(person)
            self.pose_outcomes["with_points" if points else "no_relative_points"] += 1
            for name, (x, y) in points.items():
                by_region[name].append((index, seconds, x, y))

    def _visibility_spans(self, tid, name):
        spans = []
        for i, reason in self.visibility_flags.get((tid, name), ()):
            start = self.times[i]
            end = ((i+1)/self.fps if self.fps else
                   min(start+.25, self.times[min(i+1, len(self.times)-1)]))
            if spans and spans[-1]["reason"] == reason and spans[-1]["end_seconds"] == start:
                spans[-1]["end_seconds"] = end
            else:
                spans.append(dict(start_seconds=start, end_seconds=end, reason=reason))
        return spans

    def report(self, clock_ok=True):
        duration = len(self.times)/self.fps if self.fps else (self.times[-1] if self.times else 0)
        out = dict(session_id=self.session, duration_seconds=duration, frames=len(self.times),
                   clock="source_verified" if self.fps else "live_elapsed",
                   tracks=[], identity_verified=False, review_required=True)
        if not clock_ok:
            out.update(clock="unverified", warning="Source timestamps differ from playback or could not be verified. Repetition analysis withheld.")
            return out
        out["observation_audit"] = dict(
            person_samples=sum(self.pose_outcomes.values()),
            outcomes=dict(self.pose_outcomes),
            slow_below_minimum=self.fps is not None and self.fps < 10,
        )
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
                supported = length(spans)
                coverage[name] = dict(
                    observed_frames=len(samples), analysable_seconds=supported,
                    unavailable_seconds=max(0, duration-supported), intervals=spans,
                    visibility_flags=self._visibility_spans(tid, name),
                    event_count=sum(e["body_region"] == name for e in events) if supported else None,
                )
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
                candidate_count=len(events) if usable else None, occupied_seconds=occupied if usable else None,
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
