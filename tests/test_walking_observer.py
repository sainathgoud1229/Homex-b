"""Regression tests for lower-body movement observations."""

import math
import unittest

from src.analytics.walking_observer import WalkingObserver


def make_person(track_id=1, left=0, right=0):

    landmarks = []

    for side, flexion, x in (
        ("left", left, 100),
        ("right", right, 200),
    ):

        angle = math.radians(flexion)

        points = {
            "hip": (x, 100),
            "knee": (x, 150),
            "ankle": (
                x + 50 * math.sin(angle),
                150 + 50 * math.cos(angle),
            ),
        }

        for name, (px, py) in points.items():

            landmarks.append({
                "landmark_name": f"{side}_{name}",
                "x": px,
                "y": py,
                "observable": True,
            })

    return {
        "track_id": track_id,
        "track_confirmed": True,
        "pose_available": True,
        "quality": {"quality_status": "valid"},
        "landmarks": landmarks,
    }


def alternating_person(frame, track_id=1):

    if (frame // 5) % 2 == 0:
        return make_person(track_id, left=60, right=5)

    return make_person(track_id, left=5, right=60)


class TestWalkingObserver(unittest.TestCase):

    def setUp(self):
        self.observer = WalkingObserver(fps=10)

    def test_straight_leg(self):
        angle = self.observer.knee_flexion(
            (0, 0), (0, 1), (0, 2)
        )
        self.assertAlmostEqual(angle, 0)

    def test_right_angle(self):
        angle = self.observer.knee_flexion(
            (0, 0), (0, 1), (1, 1)
        )
        self.assertAlmostEqual(angle, 90)

    def test_invalid_geometry(self):
        angle = self.observer.knee_flexion(
            (0, 0), (0, 0), (1, 1)
        )
        self.assertIsNone(angle)

    def test_stationary_person(self):
        for frame in range(50):
            result = self.observer.observe_frame(
                frame, [make_person()]
            )[0]

        self.assertTrue(result["analysis_available"])
        self.assertFalse(result["walking_like_candidate"])

    def test_alternating_leg_pattern(self):
        for frame in range(50):
            result = self.observer.observe_frame(
                frame, [alternating_person(frame)]
            )[0]

        self.assertTrue(result["walking_like_candidate"])

    def test_short_observation(self):
        for frame in range(10):
            result = self.observer.observe_frame(
                frame, [alternating_person(frame)]
            )[0]

        self.assertFalse(result["analysis_available"])

    def test_hidden_ankle(self):
        person = make_person()
        person["landmarks"][-1]["observable"] = False

        result = self.observer.observe_frame(
            0, [person]
        )[0]

        self.assertEqual(
            result["walking_status"],
            "lower_body_unavailable",
        )

    def test_missing_frame_resets_history(self):
        for frame in range(30):
            self.observer.observe_frame(
                frame, [alternating_person(frame)]
            )

        self.observer.observe_frame(30, [])

        result = self.observer.observe_frame(
            31, [alternating_person(31)]
        )[0]

        self.assertEqual(
            result["continuous_observation_seconds"], 0
        )

    def test_unconfirmed_track(self):
        person = make_person()
        person["track_confirmed"] = False

        result = self.observer.observe_frame(
            0, [person]
        )[0]

        self.assertFalse(result["analysis_available"])

    def test_independent_people(self):
        for frame in range(50):

            results = self.observer.observe_frame(
                frame,
                [
                    alternating_person(frame, 1),
                    make_person(track_id=2),
                ],
            )

        self.assertTrue(results[0]["walking_like_candidate"])
        self.assertFalse(results[1]["walking_like_candidate"])

    def test_pose_quality_warning(self):
        person = make_person()
        person["quality"]["quality_status"] = "review_required"

        result = self.observer.observe_frame(
            0, [person]
        )[0]

        self.assertFalse(result["analysis_available"])

    def test_duplicate_track_rejected(self):
        with self.assertRaises(ValueError):
            self.observer.observe_frame(
                0, [make_person(), make_person()]
            )


if __name__ == "__main__":
    unittest.main()
