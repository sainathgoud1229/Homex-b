"""Regression tests for pose quality and track association."""
import unittest

from src.vision.person_tracker import PersonTracker


def pose(x, quality="partial", width=80):
    return dict(bbox=[x, 0, x + width, 180], pose_available=True,
                quality={"quality_status": quality})


class TestPoseTrackingGuard(unittest.TestCase):
    def setUp(self):
        self.tracker = PersonTracker()

    def test_rejected_box_is_preserved_but_never_assigned(self):
        row = pose(67, "review_required", 311)
        row.update(track_id=77, track_confirmed=True)
        self.tracker.update_poses([row])
        self.assertEqual(row["bbox"], [67, 0, 378, 180])
        self.assertEqual(row["quality"]["quality_status"], "review_required")
        self.assertIsNone(row["track_id"])
        self.assertFalse(row["track_confirmed"])
        self.assertEqual(self.tracker.summary()["total_tracks_created"], 0)

    def test_unavailable_and_unknown_quality(self):
        rows = [pose(0, "unknown"), pose(140), pose(340)]
        rows[1]["pose_available"] = False
        del rows[2]["quality"]
        self.tracker.update_poses(rows)
        self.assertTrue(all(r["track_id"] is None for r in rows))

    def test_rejected_frame_does_not_confirm_track(self):
        for quality in ["valid", "review_required", "partial"]:
            row = self.tracker.update_poses([pose(50, quality)])[0]
        self.assertEqual(row["track_hits"], 2)
        self.assertFalse(row["track_confirmed"])
        self.assertTrue(self.tracker.update_poses([pose(50)])[0]["track_confirmed"])

    def test_two_tracks_and_spanning_box(self):
        a, b = self.tracker.update_poses([pose(95), pose(260)])
        bad = pose(69, "review_required", 306)
        self.tracker.update_poses([bad])
        self.assertIsNone(bad["track_id"])
        self.assertEqual(self.tracker.summary()["lost_tracks"], 2)
        c, d = self.tracker.update_poses([pose(261), pose(96)])
        self.assertEqual((c["track_id"], d["track_id"]), (b["track_id"], a["track_id"]))

    def test_empty_and_excluded_frames_advance_clock(self):
        start = self.tracker.update_poses([pose(10)])[0]["track_id"]
        for _ in range(15):
            self.tracker.update_poses([pose(10, "review_required")])
        self.assertIn(start, self.tracker.tracks)
        self.tracker.update_poses([])
        self.assertNotIn(start, self.tracker.tracks)

    def test_raw_box_api_still_works(self):
        self.assertIsNotNone(self.tracker.update([{"bbox": [0, 0, 10, 20]}])[0]["track_id"])
