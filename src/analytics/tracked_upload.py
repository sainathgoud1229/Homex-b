"""Per-upload multi-person video output. Times follow the encoded playback clock."""
import csv
import json

from src.analytics.frame_quality import scene_flag
from src.analytics.shared_session import link_report
from src.analytics.session_movement import MovementSession, source_clock_ok
import math
import time
from contextlib import ExitStack
from pathlib import Path

from src.analytics.posture_estimator import upload_posture_status


class TrackTimeline:
    """Store runs, including explicit gaps, without a tracks × frames matrix."""

    def __init__(self, session, fps):
        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("Invalid playback rate")
        self.session, self.fps = session, fps
        self.frames = 0
        self.runs = {}

    def advance(self, people):
        observed = {}
        for person in people:
            tid = person.get("track_id")
            if tid is None:
                continue
            if tid in observed or tid <= 0:
                raise ValueError("Duplicate or invalid track ID")
            if not person["track_confirmed"]:
                status = "track_tentative"
            elif not person["pose_available"] or person["quality"]["quality_status"] not in ("valid", "partial"):
                status = "pose_requires_review"
            else:
                p = person["posture"]
                status = upload_posture_status(p["hand_raise_status"], p["left_arm"], p["right_arm"])
            observed[tid] = status

        i = self.frames
        for tid, status in observed.items():
            runs = self.runs.setdefault(tid, [])
            start = runs[-1][1] if runs else 0
            if start < i:
                runs.append((start, i, "track_unavailable"))
            if runs and runs[-1][2] == status:
                runs[-1] = (runs[-1][0], i + 1, status)
            else:
                runs.append((i, i + 1, status))
        self.frames += 1
        return observed

    def intervals(self):
        for tid, runs in sorted(self.runs.items()):
            for start, stop, status in runs:
                yield self._interval(tid, start, stop, status)
            if runs[-1][1] < self.frames:
                yield self._interval(tid, runs[-1][1], self.frames, "track_unavailable")

    def _interval(self, tid, start, stop, status):
        # Match the existing timeline: inclusive last frame, exclusive end time.
        return dict(session_id=self.session, track_id=tid, start_frame=start, end_frame=stop-1,
                    start_seconds=start/self.fps, end_seconds=stop/self.fps,
                    duration_seconds=round((stop-start)/self.fps, 6),
                    hand_raise_status=status, frame_count=stop-start)


def process_tracked_video(*, input_video, person_model, pose_model, output_video,
                          landmark_csv, frame_summary_csv, session_id, inference_width,
                          timeline_csv, max_frames=None, shared_session_id=None):
    import cv2
    from src.input import VideoReader
    from src.vision.multi_person_pipeline import MultiPersonPosePipeline
    from src.analytics.video_pose_processor import (
        _build_landmark_rows, _resize_for_inference, format_timestamp,
    )

    pipeline = MultiPersonPosePipeline(person_model, pose_model)
    started = time.perf_counter()
    inference = 0.0
    count = 0
    writer = None
    with ExitStack() as stack:
        def table(path, fields):
            stream = stack.enter_context(Path(path).open("w", newline="", encoding="utf-8"))
            out = csv.DictWriter(stream, fieldnames=fields.split())
            out.writeheader()
            return out

        reader = stack.enter_context(VideoReader(str(input_video)))
        fps = reader.get_metadata()["fps"]
        timeline = TrackTimeline(session_id, fps)
        movements = MovementSession(session_id, fps)
        landmarks = table(landmark_csv, "session_id track_id track_confirmed frame_index timestamp "
                          "timestamp_seconds landmark_index landmark_name x y z visibility presence "
                          "inside_frame observable")
        frames = table(frame_summary_csv, "session_id frame_index timestamp_seconds detected_persons "
                       "successful_poses assigned_tracks confirmed_tracks unprocessed_detections inference_seconds")
        while max_frames is None or timeline.frames < max_frames:
            ok, source, _ = reader.read()
            if not ok:
                break
            i = timeline.frames
            seconds = i / fps
            image, sx, sy = _resize_for_inference(source, inference_width)
            h, w = image.shape[:2]
            size = (w - w % 2, h - h % 2)
            if writer is None:
                output_size = size
                writer = cv2.VideoWriter(str(output_video), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
                stack.callback(writer.release)
                if not writer.isOpened():
                    raise RuntimeError("Cannot open tracked video writer")
            if size != output_size:
                raise ValueError("Video dimensions changed during processing")
            before = time.perf_counter()
            scene = scene_flag(image)
            annotated, people, summary = pipeline.process_frame(image)
            elapsed = time.perf_counter() - before
            inference += elapsed
            assigned = timeline.advance(people)
            movements.add(seconds, people, scene=scene, detections=summary["detected_persons"])
            writer.write(annotated[:size[1], :size[0]])
            frames.writerow(dict(session_id=session_id, frame_index=i, timestamp_seconds=seconds,
                                  detected_persons=summary["detected_persons"],
                                  successful_poses=summary["successful_poses"],
                                  unprocessed_detections=summary["unprocessed_detections"],
                                  assigned_tracks=len(assigned),
                                  confirmed_tracks=sum(s != "track_tentative" for s in assigned.values()),
                                  inference_seconds=elapsed))
            for person in people:
                tid = person.get("track_id")
                if tid is None or assigned[tid] == "pose_requires_review":
                    continue
                for row in _build_landmark_rows(person["landmarks"], session_id, i,
                                                format_timestamp(seconds), seconds, sx, sy):
                    landmarks.writerow(dict(row, track_id=tid, track_confirmed=person["track_confirmed"]))
                    count += 1
        if not timeline.frames:
            raise ValueError("No frames decoded")
        intervals = table(timeline_csv, "session_id track_id start_frame end_frame start_seconds "
                          "end_seconds duration_seconds hand_raise_status frame_count")
        intervals.writerows(timeline.intervals())
    report = movements.report(source_clock_ok(input_video, fps, timeline.frames))
    link_report(report, shared_session_id)
    Path(timeline_csv).with_name("movement.json").write_text(
        json.dumps(report, allow_nan=False), encoding="utf-8")
    duration = time.perf_counter() - started
    return dict(processed_frames=timeline.frames, landmark_records=count, elapsed_seconds=duration,
                average_inference_seconds=inference/timeline.frames, processing_fps=timeline.frames/duration,
                track_count=len(timeline.runs))
