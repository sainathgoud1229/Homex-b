import unittest

from src.analytics.tracked_upload import TrackTimeline


def person(tid, confirmed=True, quality="valid", status="both_hands_lowered"):
    return dict(track_id=tid, track_confirmed=confirmed, pose_available=True,
                quality={"quality_status": quality},
                posture=dict(hand_raise_status=status, left_arm="lowered", right_arm="unknown"))


class TestTrackedUpload(unittest.TestCase):
    def setUp(self):
        self.t = TrackTimeline("demo", 24)

    def test_two_people_change_order(self):
        one, two = person(1), person(2, status="both_hands_raised")
        self.t.advance([one, two])
        self.t.advance([two, one])
        self.assertEqual([(x["track_id"], x["hand_raise_status"], x["frame_count"])
                          for x in self.t.intervals()],
                         [(1, "both_hands_lowered", 2), (2, "both_hands_raised", 2)])

    def test_empty_and_unassigned(self):
        self.t.advance([])
        self.t.advance([person(None)])
        self.assertEqual(list(self.t.intervals()), [])
        self.assertEqual(self.t.frames, 2)

    def test_gaps_never_switch(self):
        for frame in [[], [person(2)], [person(3)], [person(2)], []]:
            self.t.advance(frame)
        rows = [r for r in self.t.intervals() if r["track_id"] == 2]
        self.assertEqual([r["start_frame"] for r in rows], list(range(5)))
        self.assertEqual([r["hand_raise_status"] for r in rows][::2], ["track_unavailable"]*3)
        self.assertEqual(rows[-1]["end_seconds"], 5/24)

    def test_tentative_and_quality(self):
        self.t.advance([person(1, False)])
        self.t.advance([person(1, quality="review_required")])
        self.t.advance([person(1, status="unknown")])
        self.assertEqual([r["hand_raise_status"] for r in self.t.intervals()],
                         ["track_tentative", "pose_requires_review", "left_lowered_right_unknown"])

    def test_duplicate_track(self):
        with self.assertRaises(ValueError):
            self.t.advance([person(2), person(2)])
        self.assertEqual(self.t.frames, 0)

    def test_invalid_clock(self):
        for rate in (0, -2, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                TrackTimeline("demo", rate)

    def test_coverage_and_boundaries(self):
        for i in range(489):
            self.t.advance([person(2, i >= 33)] if 31 <= i < 91 else [])
        rows = list(self.t.intervals())
        self.assertEqual([r["frame_count"] for r in rows], [31, 2, 58, 398])
        self.assertEqual(sum(r["frame_count"] for r in rows), 489)
        for first, second in zip(rows, rows[1:]):
            self.assertEqual(first["end_seconds"], second["start_seconds"])
            self.assertEqual(first["end_frame"] + 1, second["start_frame"])
