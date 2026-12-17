import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from uuid import uuid4

from src.events.evidence_exporter import bounds, export


class TestEvidenceExporter(unittest.TestCase):
    def setUp(self):
        self.event = dict(session_id="demo", track_id=2, event_id=str(uuid4()),
                          start_seconds=2.375, end_seconds=4.083333,
                          interval_basis="frame_support_end_exclusive",
                          review_status="pending")
        self.report = dict(session_id="demo", target_track_id=2,
                           total_session_frames=489, session_duration_seconds=20.375,
                           total_unified_events=1)

    def test_pilot(self):
        self.assertEqual(bounds(self.event,489,24,1),(33,122,57,98))

    def test_clamp(self):
        self.assertEqual(bounds(self.event,489,24,50)[:2],(0,489))

    def test_bad_interval(self):
        for v in (-1, 8, float("nan"), 2.38):
            with self.assertRaises(ValueError):
                bounds(dict(self.event,start_seconds=v),489,24,1)

    def test_cycle(self):
        event = dict(self.event,interval_basis="source_detector_cycle_boundaries",
                     start_seconds=2.39,end_seconds=4.09)
        self.assertEqual(bounds(event,489,24,0),(57,99,57,99))

    def test_mismatch(self):
        with self.assertRaisesRegex(ValueError,"target mismatch"):
            export(Path("unused"),[dict(self.event,track_id=3)],self.report,Path("unused_out"))

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            export(Path("unused"),[self.event]*2,dict(self.report,total_unified_events=2),
                   Path("unused_out"))

    def test_multi_export(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d)/"source.mp4"
            out = Path(d)/"evidence"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                            "testsrc2=size=160x120:rate=30","-frames:v","90",str(src)],check=True)
            report = dict(self.report,total_unified_events=2,total_session_frames=90,
                          session_duration_seconds=3)
            events = [dict(self.event,event_id=str(uuid4()),start_seconds=i,end_seconds=i+1)
                      for i in (0,2)]
            rows = export(src,events,report,out,0.5,src)
            self.assertEqual([r["clip_frames"] for r in rows],[45,45])
            self.assertEqual(len(list(out.glob("*.mp4"))),4)
            self.assertEqual(json.loads((out/"manifest.json").read_text())["events"],rows)
            with self.assertRaisesRegex(ValueError,"Preserving"):
                export(src,events,report,out)
