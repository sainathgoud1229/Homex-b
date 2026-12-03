
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

SESSION_FILE = ROOT / "outputs/reports/real_video_session_analytics.csv"
REGION_FILE = ROOT / "outputs/reports/real_video_region_analytics.csv"
EVENT_FILE = ROOT / "outputs/events/real_video_event_validation.csv"

OUTPUT_FILE = ROOT / "outputs/reports/real_video_event_summary.csv"
TEXT_OUTPUT = ROOT / "outputs/reports/real_video_event_summary.txt"


def load_csv(path):
    if not path.exists():
        raise FileNotFoundError(f"Required file not found: {path}")
    return pd.read_csv(path)


def main():
    session = load_csv(SESSION_FILE)
    regions = load_csv(REGION_FILE)
    events = load_csv(EVENT_FILE)

    if len(session) != 1:
        raise ValueError("Expected exactly one session summary.")

    session_data = session.iloc[0]

    total_candidates = len(events)
    confirmed = int(events["is_confirmed_event"].fillna(False).astype(bool).sum())
    pending = int(events["validation_status"].astype(str).str.startswith("pending").sum())

    warning_count = int(
        events["validation_status"]
        .astype(str)
        .str.contains("tracking_warning", case=False)
        .sum()
    )

    summary = pd.DataFrame([{
        "session_id": session_data["session_id"],
        "video_duration_seconds": session_data["video_duration_seconds"],
        "analysable_duration_seconds": session_data["analysable_duration_seconds"],
        "unavailable_duration_seconds": session_data["unavailable_duration_seconds"],
        "frame_analysability_percentage": session_data["frame_analysability_percentage"],
        "landmark_observability_percentage": session_data["landmark_observability_percentage"],
        "candidate_count": total_candidates,
        "confirmed_event_count": confirmed,
        "pending_review_count": pending,
        "tracking_warning_count": warning_count,
        "clinical_interpretation": "not_performed",
    }])

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(OUTPUT_FILE, index=False)

    lines = [
        "REAL VIDEO EVENT SUMMARY",
        "=" * 45,
        f"Session ID: {session_data['session_id']}",
        f"Video duration: {session_data['video_duration_seconds']:.2f} seconds",
        f"Analysable duration: {session_data['analysable_duration_seconds']:.2f} seconds",
        f"Unavailable duration: {session_data['unavailable_duration_seconds']:.2f} seconds",
        f"Frame analysability: {session_data['frame_analysability_percentage']:.2f}%",
        f"Landmark observability: {session_data['landmark_observability_percentage']:.2f}%",
        "",
        f"Movement candidates: {total_candidates}",
        f"Confirmed events: {confirmed}",
        f"Pending review: {pending}",
        f"Candidates with tracking warnings: {warning_count}",
        "",
        "BODY REGION OBSERVABILITY",
        "-" * 45,
    ]

    for _, row in regions.iterrows():
        lines.append(
            f"{row['body_region']}: "
            f"{row['observability_percentage']:.2f}%"
        )

    lines.extend([
        "",
        "IMPORTANT:",
        "All movement candidates require human review.",
        "No clinical interpretation or diagnosis was performed.",
        "Machine-generated candidates are not confirmed events.",
    ])

    TEXT_OUTPUT.write_text("\n".join(lines), encoding="utf-8")

    print("\nEVENT SUMMARY GENERATED")
    print("=" * 45)
    print(summary.to_string(index=False))
    print(f"\nCSV: {OUTPUT_FILE}")
    print(f"Report: {TEXT_OUTPUT}")


if __name__ == "__main__":
    main()
