
from pathlib import Path
from datetime import datetime
import subprocess
import pandas as pd

ROOT = Path(__file__).resolve().parent

CSV_PATH = ROOT / "outputs/events/real_video_human_review.csv"
CLIP_DIR = ROOT / "outputs/clips"

df = pd.read_csv(CSV_PATH, dtype=str).fillna("")

def open_video(filename):
    video_path = CLIP_DIR / filename

    if not video_path.exists():
        print(f"Video not found: {video_path}")
        return

    windows_path = subprocess.check_output(
        ["wslpath", "-w", str(video_path)],
        text=True
    ).strip()

    subprocess.Popen([
        "cmd.exe", "/c", "start", "", windows_path
    ])

def ask_choice(prompt, choices):
    while True:
        value = input(prompt).strip().lower()

        if value in choices:
            return value

        print("Choose one of:", ", ".join(choices))

for index, row in df.iterrows():

    if row["review_decision"] != "pending":
        continue

    print("\n" + "=" * 55)
    print(f"REVIEWING {row['candidate_id']}")
    print(f"Landmark: {row['landmark']}")
    print(
        f"Interval: {row['candidate_start_seconds']} - "
        f"{row['candidate_end_seconds']} seconds"
    )
    print(f"Clip: {row['clip_filename']}")
    print(f"Tracking warning: {row['tracking_warning'] or 'None'}")
    print("=" * 55)

    open_video(row["clip_filename"])

    input("Watch the video. Press Enter when finished...")

    decision = ask_choice(
        "Decision (supported / unclear / artifact): ",
        ["supported", "unclear", "artifact"]
    )

    tracking = ask_choice(
        "Tracking quality (good / poor / unclear): ",
        ["good", "poor", "unclear"]
    )

    if decision == "supported":
        visually_supported = "True"
    elif decision == "artifact":
        visually_supported = "False"
    else:
        visually_supported = "Unknown"

    observations = input("What did you observe? ").strip()
    notes = input("Additional notes (optional): ").strip()

    df.at[index, "review_decision"] = decision
    df.at[index, "movement_visually_supported"] = visually_supported
    df.at[index, "tracking_quality"] = tracking
    df.at[index, "reviewer_observations"] = observations
    df.at[index, "reviewer_notes"] = notes
    df.at[index, "reviewed_at"] = datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    # Save after every candidate to prevent losing review progress.
    df.to_csv(CSV_PATH, index=False)

    print(f"\nSaved review for {row['candidate_id']}")

print("\n" + "=" * 55)
print("REVIEW SESSION FINISHED")
print("=" * 55)
print(df["review_decision"].value_counts().to_string())
print(f"\nUpdated file: {CSV_PATH}")
