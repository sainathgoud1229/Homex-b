
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

CANDIDATE_FILE = ROOT / "outputs/events/real_video_wrist_candidate_events.csv"
REVIEW_FILE = ROOT / "outputs/events/real_video_human_review.csv"
OUTPUT_FILE = ROOT / "outputs/events/real_video_event_validation.csv"


def clean_value(value):
    """Convert missing values into empty strings safely."""
    if pd.isna(value):
        return ""
    return str(value).strip()


def load_data():
    if not CANDIDATE_FILE.exists():
        raise FileNotFoundError(f"Missing file: {CANDIDATE_FILE}")

    if not REVIEW_FILE.exists():
        raise FileNotFoundError(f"Missing file: {REVIEW_FILE}")

    candidates = pd.read_csv(CANDIDATE_FILE)
    reviews = pd.read_csv(REVIEW_FILE)

    return candidates, reviews


def validate_candidates(candidates, reviews):
    candidates = candidates.copy().reset_index(drop=True)
    reviews = reviews.copy().reset_index(drop=True)

    if len(candidates) != len(reviews):
        raise ValueError("Candidate and review row counts do not match.")

    candidates["candidate_number"] = range(1, len(candidates) + 1)

    # Verify that candidate and review records match.
    for index, candidate in candidates.iterrows():
        review = reviews.iloc[index]

        checks = [
            clean_value(candidate["session_id"])
            == clean_value(review["session_id"]),

            clean_value(candidate["landmark"])
            == clean_value(review["landmark"]),

            abs(
                float(candidate["start_seconds"])
                - float(review["candidate_start_seconds"])
            ) < 0.001,

            abs(
                float(candidate["end_seconds"])
                - float(review["candidate_end_seconds"])
            ) < 0.001,

            int(candidate["candidate_number"])
            == int(review["candidate_number"]),
        ]

        if not all(checks):
            raise ValueError(
                f"Candidate/review mismatch at row {index + 1}."
            )

    review_columns = [
        "candidate_id",
        "review_decision",
        "movement_visually_supported",
        "tracking_quality",
        "reviewer_observations",
        "reviewer_notes",
        "reviewed_at",
    ]

    result = pd.concat(
        [
            candidates,
            reviews[review_columns].reset_index(drop=True),
        ],
        axis=1,
    )

    def get_validation_status(row):
        decision = clean_value(row["review_decision"]).lower()
        warning = clean_value(row["tracking_warning"])
        detected = clean_value(row["candidate_detected"]).lower()
        synthetic = clean_value(row["is_synthetic_test"]).lower()

        if synthetic in ("true", "1"):
            return "excluded_synthetic_test"

        if detected not in ("true", "1"):
            return "not_detected"

        if decision == "artifact":
            return "rejected_as_visual_artifact"

        if decision == "unclear":
            return "inconclusive_requires_further_review"

        if decision == "supported":
            if warning:
                return "visually_supported_with_tracking_warning"
            return "visually_supported_candidate"

        if warning:
            return "pending_review_tracking_warning"

        return "pending_visual_review"

    result["validation_status"] = result.apply(
        get_validation_status,
        axis=1,
    )

    result["is_confirmed_event"] = (
        result["validation_status"]
        == "visually_supported_candidate"
    )

    result["data_source"] = "real_video"
    result["clinical_interpretation"] = "not_performed"

    return result


def main():
    candidates, reviews = load_data()

    validated = validate_candidates(candidates, reviews)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    validated.to_csv(OUTPUT_FILE, index=False)

    print("\n" + "=" * 55)
    print("REAL VIDEO EVENT VALIDATION")
    print("=" * 55)

    print(f"Session ID: {validated['session_id'].iloc[0]}")
    print(f"Candidates processed: {len(validated)}")

    print("\nValidation status:")
    print(validated["validation_status"].value_counts().to_string())

    print(
        "\nConfirmed events:",
        int(validated["is_confirmed_event"].sum()),
    )

    print(f"\nOutput saved to:\n{OUTPUT_FILE}")


if __name__ == "__main__":
    main()

