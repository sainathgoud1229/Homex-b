"""Regression tests for unified observation events."""

import unittest

from src.events.observation_events import (
    ObservationEventEngine,
    format_timestamp,
)


def row(frame, track=1, raised=True, confirmed=True):

    return {
        "session_id": "TEST-001",
        "frame_index": frame,
        "track_id": track,
        "track_confirmed": confirmed,
        "pose_available": True,
        "quality_status": "valid",
        "posture": {
            "analysis_available": True,
            "left_arm": "lowered",
            "right_arm": "raised" if raised else "unknown",
        },
    }


class TestObservationEvents(unittest.TestCase):

    def setUp(self):
        self.engine = ObservationEventEngine(
            fps=10,
            minimum_support_seconds=0.25,
        )

    def build(self, rows, candidates=()):
        return self.engine.build(
            rows,
            session_id="TEST-001",
            target_track_id=1,
            repetition_candidates=candidates,
        )

    def test_timestamp(self):
        self.assertEqual(
            format_timestamp(3661.234),
            "01:01:01.234",
        )

    def test_continuous_event(self):
        events = self.build([row(i) for i in range(10)])

        self.assertEqual(len(events), 1)
        self.assertAlmostEqual(events[0]["duration_seconds"], 1)
        self.assertIsNone(events[0]["frequency_hz"])
        self.assertEqual(events[0]["review_status"], "pending")

    def test_short_signal_excluded(self):
        self.assertEqual(self.build([row(0), row(1)]), [])

    def test_gap_splits_events(self):

        records = [
            row(i) for i in [0, 1, 2, 5, 6, 7]
        ]

        events = self.build(records)

        self.assertEqual(len(events), 2)
        self.assertAlmostEqual(events[0]["end_seconds"], 0.3)
        self.assertAlmostEqual(events[1]["start_seconds"], 0.5)

    def test_unknown_splits_events(self):

        records = [row(i) for i in range(7)]
        records[3] = row(3, raised=False)

        self.assertEqual(len(self.build(records)), 2)

    def test_unconfirmed_excluded(self):

        records = [
            row(i, confirmed=False)
            for i in range(10)
        ]

        self.assertEqual(self.build(records), [])

    def test_other_person_excluded(self):

        records = [row(i, track=2) for i in range(10)]

        self.assertEqual(self.build(records), [])

    def test_stable_event_ids(self):

        records = [row(i) for i in range(10)]

        self.assertEqual(
            self.build(records),
            self.build(records),
        )

    def test_duplicate_frame_rejected(self):

        with self.assertRaises(ValueError):
            self.build([row(0), row(0)])

    def test_repetition_normalization(self):

        candidate = {
            "candidate_id": "CAND-001",
            "session_id": "TEST-001",
            "track_id": 1,
            "is_synthetic_test": False,
            "candidate_detected": True,
            "start_seconds": 1.0,
            "end_seconds": 5.0,
            "landmark": "right_wrist",
            "method": "repetition_detector_v1",
            "frequency_hz": 1.0,
            "confidence": 92.0,
            "confidence_method": "experimental_signal_evidence_v1",
            "observability_percentage": 100.0,
            "cycle_count": 4,
        }

        events = self.build([], [candidate])

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "repetition")
        self.assertEqual(events[0]["frequency_hz"], 1.0)
        self.assertEqual(events[0]["duration_seconds"], 4.0)
        self.assertEqual(
            events[0]["source_candidate_id"], "CAND-001"
        )

        candidate["is_synthetic_test"] = True

        self.assertEqual(self.build([], [candidate]), [])

    def test_independent_orientation_and_posture(self):

        records = [row(i) for i in range(10)]

        for record in records:

            record["body_orientation"] = {
                "analysis_available": True,
                "orientation_status": "frontal_plane_candidate",
            }

        events = self.build(records)

        self.assertEqual(len(events), 2)

        self.assertEqual(
            {event["event_type"] for event in events},
            {"orientation", "posture"},
        )


if __name__ == "__main__":
    unittest.main()
