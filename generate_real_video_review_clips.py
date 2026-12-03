from pathlib import Path
import math
import cv2
import pandas as pd

# Project paths
ROOT = Path.cwd()
CSV_PATH = ROOT / "outputs/events/real_video_wrist_candidate_events.csv"
VIDEO_PATH = ROOT / "outputs/clips/real_arm_movement_01_annotated.mp4"
OUTPUT_DIR = ROOT / "outputs/clips"
MANIFEST_PATH = ROOT / "outputs/events/real_video_review_clip_manifest.csv"

CONTEXT_SECONDS = 1.5

def main():
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"Candidate CSV not found: {CSV_PATH}")

    if not VIDEO_PATH.exists():
        raise FileNotFoundError(f"Annotated video not found: {VIDEO_PATH}")

    candidates = pd.read_csv(CSV_PATH)

    required = {
        "session_id", "landmark", "start_seconds",
        "end_seconds", "candidate_status", "review_required"
    }
    missing = required - set(candidates.columns)
    if missing:
        raise ValueError(f"Missing CSV columns: {sorted(missing)}")

    # Only process actual, non-synthetic candidates.
    candidates = candidates[
        (candidates["candidate_detected"] == True)
        & (candidates["is_synthetic_test"] == False)
    ].reset_index(drop=True)

    if candidates.empty:
        raise ValueError("No real candidate events found in the CSV.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(VIDEO_PATH))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {VIDEO_PATH}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    if fps <= 0 or total_frames <= 0:
        cap.release()
        raise RuntimeError("Video FPS or frame count is invalid.")

    video_duration = total_frames / fps

    print("\nVIDEO INFORMATION")
    print(f"Resolution: {width} x {height}")
    print(f"FPS: {fps:.3f}")
    print(f"Frames: {total_frames}")
    print(f"Duration: {video_duration:.2f} seconds")
    print(f"Candidates: {len(candidates)}")

    manifest = []

    for index, row in candidates.iterrows():
        clip_number = index + 1
        candidate_start = float(row["start_seconds"])
        candidate_end = float(row["end_seconds"])

        clip_start = max(0.0, candidate_start - CONTEXT_SECONDS)
        clip_end = min(video_duration, candidate_end + CONTEXT_SECONDS)

        start_frame = max(0, int(math.floor(clip_start * fps)))
        end_frame = min(total_frames, int(math.ceil(clip_end * fps)))

        output_path = OUTPUT_DIR / f"review_candidate_{clip_number:03d}.mp4"

        # Use a separate writer for each review clip.
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(
            str(output_path), fourcc, fps, (width, height)
        )

        if not writer.isOpened():
            cap.release()
            raise RuntimeError(f"Could not create video: {output_path}")

        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
        frames_written = 0

        while start_frame + frames_written < end_frame:
            success, frame = cap.read()
            if not success:
                break

            frame_number = start_frame + frames_written
            timestamp = frame_number / fps

            landmark = str(row["landmark"])
            status = str(row["candidate_status"])
            warning = row.get("tracking_warning", "")
            warning = "" if pd.isna(warning) else str(warning)

            # Candidate interval indicator.
            inside_candidate = candidate_start <= timestamp <= candidate_end

            label_1 = f"Candidate {clip_number:03d} | {landmark}"
            label_2 = (
                f"Time: {timestamp:.2f}s | "
                f"Candidate: {candidate_start:.2f}-{candidate_end:.2f}s"
            )
            label_3 = (
                "WITHIN CANDIDATE INTERVAL"
                if inside_candidate else "CONTEXT"
            )

            cv2.rectangle(frame, (10, 10), (width - 10, 112), (0, 0, 0), -1)
            cv2.putText(
                frame, label_1, (25, 38),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2
            )
            cv2.putText(
                frame, label_2, (25, 68),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2
            )
            cv2.putText(
                frame, label_3, (25, 96),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65,
                (0, 255, 0) if inside_candidate else (255, 255, 255), 2
            )

            writer.write(frame)
            frames_written += 1

        writer.release()

        if frames_written == 0:
            output_path.unlink(missing_ok=True)
            print(f"FAILED: Candidate {clip_number:03d} — no frames read.")
            continue

        file_size_mb = output_path.stat().st_size / (1024 * 1024)

        manifest.append({
            "session_id": row["session_id"],
            "candidate_number": clip_number,
            "landmark": row["landmark"],
            "candidate_start_seconds": candidate_start,
            "candidate_end_seconds": candidate_end,
            "clip_start_seconds": start_frame / fps,
            "clip_end_seconds": (start_frame + frames_written) / fps,
            "frames_written": frames_written,
            "fps": fps,
            "candidate_status": row["candidate_status"],
            "tracking_warning": warning,
            "review_required": row["review_required"],
            "clip_filename": output_path.name,
            "file_size_mb": round(file_size_mb, 2),
        })

        print(
            f"\nCREATED: {output_path.name}"
            f"\n  Landmark: {landmark}"
            f"\n  Clip duration: {frames_written / fps:.2f}s"
            f"\n  File size: {file_size_mb:.2f} MB"
        )

    cap.release()

    if not manifest:
        raise RuntimeError("No review clips were successfully generated.")

    manifest_df = pd.DataFrame(manifest)
    manifest_df.to_csv(MANIFEST_PATH, index=False)

    print("\n" + "=" * 55)
    print("REVIEW CLIP GENERATION COMPLETED")
    print("=" * 55)
    print(f"Successfully created: {len(manifest)} clips")
    print(f"Manifest: {MANIFEST_PATH}")
    print("\nGenerated clips:")

    for item in manifest:
        print(f"  {item['clip_filename']}")

    print("\nAll candidates still require visual review.")
    print("These clips are not confirmed movement events.")

if __name__ == "__main__":
    main()
