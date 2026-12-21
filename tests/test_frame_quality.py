import unittest
from unittest.mock import patch

import numpy as np
from src.analytics.frame_quality import scene_flag, quality_spans
from src.analytics.session_movement import MovementSession


class SceneTests(unittest.TestCase):
    def test_dark_and_flat(self):
        frame = np.zeros((90, 160, 3), dtype=np.uint8)
        self.assertEqual(scene_flag(frame), "near_black")
        self.assertEqual(scene_flag(frame+128), "flat_image")

    def test_dim(self):
        frame = np.tile(np.arange(60, dtype=np.uint8)[None, :, None], (40, 1, 3))
        self.assertEqual(scene_flag(frame), "dim_scene")

    def test_soft_gradient(self):
        frame = np.tile(np.arange(200, dtype=np.uint8)[None, :, None], (40, 1, 3))
        self.assertEqual(scene_flag(frame), "low_detail")

    def test_textured(self):
        frame = np.random.default_rng(4).integers(0, 256, (360, 640, 3), dtype=np.uint8)
        self.assertIsNone(scene_flag(frame))

    def test_interval_edges(self):
        spans = quality_spans([0,.1,.2,.3], ["dim_scene","dim_scene",None,"dim_scene"], 10)
        self.assertEqual([(s["frames"],s["end_seconds"]) for s in spans], [(2,.2),(1,.4)])

    def test_live_stall(self):
        spans = quality_spans([0,2], ["flat_image"]*2, None)
        self.assertEqual(len(spans), 2)
        self.assertEqual(spans[0]["end_seconds"], .25)

    def test_no_detection_excludes_samples(self):
        m = MovementSession("s",24)
        m.add(0,[{"track_id":2}],detections=0)
        m.add(1/24,[{"track_id":2}],scene="near_black")
        report = m.report()
        self.assertEqual(report["tracks"],[])
        self.assertEqual(report["scene_quality"]["intervals"][0]["reason"], "person_not_detected")

    def test_excluded_gap_blocks_experimental_review(self):
        m = MovementSession("s",24)
        m.add(0,[{"track_id":2,"track_confirmed":False}])
        m.add(1/24,[],scene="flat_image")
        with patch("src.analytics.session_movement.slow_elbow_reviews",
                   return_value=[dict(start_seconds=0,end_seconds=.08)]):
            self.assertEqual(m.report()["tracks"][0]["slow_elbow_reviews"],[])

    def test_quality_downgrade_preserves_signal_label(self):
        m = MovementSession("s",24)
        m.add(0,[{"track_id":2,"track_confirmed":False}],scene="dim_scene")
        with patch("src.analytics.session_movement.slow_elbow_reviews",
                   return_value=[dict(start_seconds=0,end_seconds=.03,confidence_label="High")]):
            e=m.report()["tracks"][0]["slow_elbow_reviews"][0]
            self.assertEqual((e["confidence_label"],e["signal_confidence_label"]),("Low","High"))
            self.assertTrue(e["review_required"])
