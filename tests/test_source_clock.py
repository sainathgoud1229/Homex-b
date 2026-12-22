import json
import subprocess
import unittest
from unittest.mock import patch

from src.analytics.session_movement import check_source_clock


class TestSourceClock(unittest.TestCase):
    def check(self, times):
        data = {"frames": [{"best_effort_timestamp_time": t, "side_data_list": [{}]}
                           for t in times]}
        with patch("subprocess.check_output", return_value=json.dumps(data)):
            return check_source_clock("video.mp4", 25, 3)

    def test_offset_and_side_data(self):
        self.assertTrue(self.check([2, 2.04, 2.08])[0])

    def test_bad_timing_withheld(self):
        for times in ([0, .04], [0, .04, .04], [0, .04, .082],
                      [0, "N/A", .08], [0, .04, "nan"]):
            with self.subTest(times=times):
                self.assertFalse(self.check(times)[0])

    def test_timeout_distinguished(self):
        with patch("subprocess.check_output", side_effect=subprocess.TimeoutExpired("ffprobe", 360)):
            ok, detail = check_source_clock("video.mp4", 25, 3)
        self.assertFalse(ok)
        self.assertIn("timed out", detail)
