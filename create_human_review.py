from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent

MANIFEST_PATH = (
    ROOT / "outputs/events/real_video_review_clip_manifest.csv"
)

OUTPUT_PATH = (
    ROOT / "outputs/events/real_video_human_review.csv"
)

if not MANIFEST_PATH.exists():
    raise FileNotFoundError(
        f"Manifest not found: {MANIFEST_PATH}"
    )

manifest = pd.read_csv(MANIFEST_PATH)

required_columns = [
    "session_id",
    "candidate_number",
    "landmark",
    "candidate_start_seconds",
    "candidate_end_seconds",
    "candidate_status",
    "tracking_warning",
    "review_required",
    "clip_filename",
]

missing = [
    column for column in required_columns
    if column not in manifest.columns
]

if missing:
    raise ValueError(
        f"Missing columns: {missing}\n"
        f"Available columns: {list(manifest.columns)}"
    )

review = manifest[required_columns].copy()

review.insert(
    0,
    "candidate_id",
    review["candidate_number"].apply(
        lambda number: f"CAND-{int(number):03d}"
    )
)

review["review_decision"] = "pending"
review["movement_visually_supported"] = ""
review["tracking_quality"] = "not_reviewed"
review["reviewer_observations"] = ""
review["reviewer_notes"] = ""
review["reviewed_at"] = ""

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True
)

review.to_csv(OUTPUT_PATH, index=False)

print("\n" + "=" * 55)
print("HUMAN REVIEW TEMPLATE CREATED SUCCESSFULLY")
print("=" * 55)

print(f"\nTotal candidates: {len(review)}")
print(f"Output file: {OUTPUT_PATH}")

print("\nReview records:")
print(
    review[
        ["candidate_id", "landmark", "clip_filename", "review_decision"]
    ].to_string(index=False)
)

print("\nAll candidates are pending human review.")
