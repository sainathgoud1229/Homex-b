"""Regression tests for independent per-person posture."""

import unittest
from copy import deepcopy

from src.vision.multi_person_pipeline import MultiPersonPosePipeline
from src.analytics.posture_estimator import PostureEstimator


def landmark(name, x, y, observable=True):
    return {
        "landmark_name": name,
        "x": x,
        "y": y,
        "observable": observable,
    }


def make_person(
    track_id=1,
    left_wrist_y=160,
    right_wrist_y=160,
    left_visible=True,
    right_visible=True,
    quality="valid",
    pose_available=True,
):
    return {
        "track_id": track_id,
        "pose_available": pose_available,
        "quality": {"quality_status": quality},
        "landmarks": [
            landmark("left_shoulder", 100, 100),
            landmark("right_shoulder", 200, 100),
            landmark(
                "left_wrist",
                100,
                left_wrist_y,
                left_visible,
            ),
            landmark(
                "right_wrist",
                200,
                right_wrist_y,
                right_visible,
            ),
        ],
    }


class TestMultiPersonPosture(unittest.TestCase):

    def setUp(self):
        self.pipeline = MultiPersonPosePipeline.__new__(
            MultiPersonPosePipeline
        )
        self.pipeline.posture_estimator = PostureEstimator()

    def estimate(self, person):
        return self.pipeline._estimate_person_posture(person)

    def test_right_hand_raised(self):
        result = self.estimate(
            make_person(right_wrist_y=40)
        )
        self.assertEqual(
            result["hand_raise_status"],
            "right_hand_raised",
        )
        self.assertEqual(
            result["right_arm_direction"], "up"
        )

    def test_left_hand_raised(self):
        result = self.estimate(
            make_person(left_wrist_y=40)
        )
        self.assertEqual(
            result["hand_raise_status"],
            "left_hand_raised",
        )

    def test_both_hands_raised(self):
        result = self.estimate(
            make_person(
                left_wrist_y=40,
                right_wrist_y=40,
            )
        )
        self.assertEqual(
            result["hand_raise_status"],
            "both_hands_raised",
        )

    def test_both_hands_lowered(self):
        result = self.estimate(make_person())
        self.assertEqual(
            result["hand_raise_status"],
            "both_hands_lowered",
        )

    def test_hidden_wrist(self):
        result = self.estimate(
            make_person(
                right_wrist_y=40,
                left_visible=False,
                quality="partial",
            )
        )
        self.assertEqual(
            result["hand_raise_status"],
            "right_raised_left_unknown",
        )
        self.assertEqual(
            result["observation_status"],
            "partial_observation",
        )

    def test_pose_unavailable(self):
        result = self.estimate(
            make_person(pose_available=False)
        )
        self.assertFalse(result["analysis_available"])
        self.assertEqual(
            result["hand_raise_status"], "unknown"
        )
        self.assertEqual(
            result["observation_status"],
            "pose_unavailable",
        )

    def test_pose_quality_warning(self):
        result = self.estimate(
            make_person(
                right_wrist_y=40,
                quality="review_required",
            )
        )
        self.assertFalse(result["analysis_available"])
        self.assertEqual(
            result["hand_raise_status"], "unknown"
        )

    def test_missing_shoulders(self):
        person = make_person()
        person["landmarks"][0]["observable"] = False

        result = self.estimate(person)

        self.assertFalse(result["analysis_available"])
        self.assertEqual(
            result["observation_status"],
            "insufficient_observable_landmarks",
        )

    def test_independent_people(self):
        people = [
            make_person(track_id=1, right_wrist_y=40),
            make_person(track_id=2),
            make_person(track_id=3, left_wrist_y=40),
        ]

        results = {
            person["track_id"]: self.estimate(person)
            for person in people
        }

        self.assertEqual(
            results[1]["hand_raise_status"],
            "right_hand_raised",
        )
        self.assertEqual(
            results[2]["hand_raise_status"],
            "both_hands_lowered",
        )
        self.assertEqual(
            results[3]["hand_raise_status"],
            "left_hand_raised",
        )

    def test_original_observations_preserved(self):
        person = make_person()
        original = deepcopy(person)

        self.estimate(person)

        self.assertEqual(person, original)


if __name__ == "__main__":
    unittest.main()
