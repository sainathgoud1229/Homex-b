"""Export SAACHIVYA MEDICAL unified events from constant-frame-rate video. Run from the homfx root."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile
from uuid import UUID

def check(condition, message):
    if not condition:
        raise ValueError(message)


def probe(path, frames, fps):
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,pix_fmt,duration:frame=best_effort_timestamp_time",
        "-of", "json", str(path)
    ]))
    times = [float(f["best_effort_timestamp_time"]) for f in data["frames"]]
    check(len(times) == frames, f"Expected {frames} frames, found {len(times)}")
    check(all(abs(t-times[0]-i/fps) < 0.001 for i,t in enumerate(times)),
          "Frame timestamps disagree with the session clock")
    stream = data["streams"][0]
    check(abs(float(stream["duration"])-frames/fps) < 0.001, f"Duration mismatch {stream}")
    return stream


def bounds(event, count, fps, padding):
    check(event["interval_basis"] in ("frame_support_end_exclusive","source_detector_cycle_boundaries"),
          "Unsupported interval basis")
    a, b = (event[k]*fps for k in ("start_seconds", "end_seconds"))
    if event["interval_basis"] == "source_detector_cycle_boundaries":
        check(0 <= a < b <= count+0.0001, "Invalid cycle interval")
        a,b = (round(v) if abs(v-round(v)) < 0.0001 else fn(v)
               for v,fn in [(a,math.floor),(b,math.ceil)])
    check(all(math.isfinite(v) and abs(v-round(v)) < 0.0001 for v in (a,b)),
          "Event boundaries do not align with video frames")
    a,b = round(a),round(b)
    check(0 <= a < b <= count, "Invalid event interval")
    check(math.isfinite(padding) and padding >= 0, "Invalid padding")
    p = math.ceil(min(padding, count/fps)*fps)
    return max(0,a-p), min(count,b+p), a,b


def encode(source, clip, lo, hi, rate, annotated=None):
    trim = f"trim=start_frame={lo}:end_frame={hi},setpts=PTS-STARTPTS"
    filters = trim + ",pad=ceil(iw/2)*2:ceil(ih/2)*2"
    inputs = ["-i", str(source), "-map", "0:v:0", "-vf", filters]
    if annotated:
        inputs = ["-i", str(annotated), "-i", str(clip),
                  "-filter_complex", f"[0:v]{filters}[left];[1:v]setpts=PTS-STARTPTS[right];[left][right]hstack=shortest=1[v]",
                  "-map", "[v]"]
        clip = clip.with_suffix(".comparison.mp4")
    subprocess.run([
        "ffmpeg","-nostdin","-v","error","-xerror","-n", *inputs,
        "-an","-map_metadata","-1","-map_chapters","-1",
        "-r",rate,"-fps_mode","cfr","-c:v","libx264","-bf","0",
        "-pix_fmt","yuv420p","-crf","18","-movie_timescale","120000",
        "-movflags","+faststart",str(clip)
    ], check=True)
    return clip


def export(source, events, report, output, padding=1.0, annotated=None, expected_hash=None):
    from fractions import Fraction
    check(not output.exists(), f"Preserving existing directory {output}")
    n = report["total_session_frames"]
    duration = report["session_duration_seconds"]
    check(type(n) is int and n > 0 and math.isfinite(duration) and duration > 0,
          "Invalid session clock")
    check(len(events) == report["total_unified_events"], "Event count mismatch")
    fps = n/duration
    plan = {}
    for event in events:
        check(event["session_id"] == report["session_id"] and
              event["track_id"] == report["target_track_id"], "Session or target mismatch")
        name = str(UUID(event["event_id"])) + ".mp4"
        check(name not in plan, "Duplicate event ID")
        plan[name] = event, bounds(event,n,fps,padding)
    with source.open("rb") as f:
        digest = hashlib.file_digest(f,"sha256").hexdigest()
    if expected_hash:
        check(digest == expected_hash, "Source hash mismatch")
    probe(source,n,fps)
    if annotated:
        probe(annotated,n,fps)
    rate = str(Fraction(fps).limit_denominator(100000))
    rows = []
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        folder = Path(tmp)
        for name,(event,(lo,hi,a,b)) in plan.items():
            clip = encode(source,folder/name,lo,hi,rate)
            info = probe(clip,hi-lo,fps)
            check(info["codec_name"]=="h264" and info["pix_fmt"]=="yuv420p","Encoding mismatch")
            row = dict(event, clip_filename=name, source_start_frame=lo,
                       source_end_frame_exclusive=hi, clip_frames=hi-lo,
                       clip_start_seconds=lo/fps, clip_end_seconds=hi/fps,
                       event_offset_seconds=max(0,event["start_seconds"]-lo/fps),
                       event_end_offset_seconds=min((hi-lo)/fps,event["end_seconds"]-lo/fps),
                       full_frame=True, source_sha256=digest)
            if annotated:
                comparison = encode(source,clip,lo,hi,rate,annotated)
                probe(comparison,hi-lo,fps)
                row["comparison_filename"] = comparison.name
            rows.append(row)
        (folder/"manifest.json").write_text(json.dumps(
            dict(source=source.name, source_sha256=digest, fps=fps,
                 validation=report, events=rows),indent=2,allow_nan=False))
        with (folder/"index.csv").open("w",newline="") as file:
            fields = list(dict.fromkeys(k for row in rows for k in row)) or ["event_id","clip_filename"]
            writer = csv.DictWriter(file,fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        folder.rename(output)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--base",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--annotated",type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--padding",type=float,default=1.0)
    args = parser.parse_args()
    rows = export(args.source,json.loads((args.base/"unified_events.json").read_text()),
                  json.loads((args.base/"unified_validation_report.json").read_text()),
                  args.output,args.padding,args.annotated,args.sha256)
    for row in rows:
        print(row["clip_filename"], row["clip_frames"], "frames", row.get("review_status"))
    print("Verified",len(rows),"exports in",args.output)
