import unittest

from src.analytics.body_orientation import BodyOrientationEstimator


def make_person(shoulders=(200, 100), hips=(185, 115)):

    coordinates = [
        ("left_shoulder", shoulders[0], 100),
        ("right_shoulder", shoulders[1], 100),
        ("left_hip", hips[0], 200),
        ("right_hip", hips[1], 200),
    ]

    return {
        "pose_available": True,
        "quality": {"quality_status": "valid"},
        "landmarks": [
            {
                "landmark_name": name,
                "x": x,
                "y": y,
                "observable": True,
            }
            for name, x, y in coordinates
        ],
    }


class TestBodyOrientation(unittest.TestCase):

    def test_unknown_camera_mirroring(self):
        result = BodyOrientationEstimator().estimate(make_person())
        self.assertEqual(
            result["orientation_status"],
            "frontal_plane_candidate",
        )

    def test_front_facing(self):
        result = BodyOrientationEstimator(
            mirrored=False
        ).estimate(make_person())

        self.assertEqual(
            result["orientation_status"],
            "front_facing_candidate",
        )

    def test_back_facing(self):
        person = make_person((100, 200), (115, 185))
        result = BodyOrientationEstimator(
            mirrored=False
        ).estimate(person)

        self.assertEqual(
            result["orientation_status"],
            "back_facing_candidate",
        )

    def test_mirrored_camera(self):
        result = BodyOrientationEstimator(
            mirrored=True
        ).estimate(make_person())

        self.assertEqual(
            result["orientation_status"],
            "back_facing_candidate",
        )

    def test_side_on(self):
        person = make_person((155, 145), (154, 146))
        result = BodyOrientationEstimator().estimate(person)

        self.assertEqual(
            result["orientation_status"],
            "side_on_candidate",
        )

    def test_missing_shoulder(self):
        person = make_person()
        person["landmarks"][0]["observable"] = False

        result = BodyOrientationEstimator().estimate(person)
        self.assertFalse(result["analysis_available"])

    def test_quality_warning(self):
        person = make_person()
        person["quality"]["quality_status"] = "review_required"

        result = BodyOrientationEstimator().estimate(person)
        self.assertFalse(result["analysis_available"])

    def test_conflicting_order(self):
        person = make_person((200, 100), (115, 185))
        result = BodyOrientationEstimator().estimate(person)

        self.assertEqual(
            result["orientation_status"],
            "orientation_uncertain",
        )

    def test_unavailable_pose(self):
        person = make_person()
        person["pose_available"] = False

        result = BodyOrientationEstimator().estimate(person)
        self.assertFalse(result["analysis_available"])


if __name__ == "__main__":
    unittest.main()
