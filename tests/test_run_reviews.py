import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app.storage import session_repository as repo
from backend.app.storage import history, reviews


class TestRunReviews(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for module, key, path in [(repo, "SESSION_DB_PATH", self.root/"test.db"),
                                  (reviews, "RESULTS_DIR", self.root/"results"),
                                  (reviews, "UPLOAD_DIR", self.root/"uploads")]:
            p = patch.object(module, key, path)
            p.start()
            self.addCleanup(p.stop)
        repo.initialize_database()
        history.initialize_history()
        reviews.initialize_reviews()
        self.job = "1"*32
        self.sid = repo.create_session("uploaded_video")["session_id"]
        repo.update_session(self.sid, status="processing")
        history.complete_upload(self.sid, self.job, {}, True)
        folder = reviews.RESULTS_DIR/self.job
        folder.mkdir(parents=True)
        reviews.UPLOAD_DIR.mkdir()
        self.clip = reviews.UPLOAD_DIR/(self.job+".mp4")
        self.clip.write_bytes(b"test")
        self.report = dict(session_id=self.sid, tracks=[dict(track_id=4, events=[],
            slow_elbow_reviews=[dict(event_id="e", body_region="both_elbows",
                                     start_time="00:00:01.000", end_time="00:00:11.000")])])
        self.file = folder/"movement.json"
        self.file.write_text(json.dumps(self.report))
        self.notes = {"e": dict(decision="Supported", note="sample")}

    def test_persistence(self):
        original = self.file.read_bytes()
        reviews.save_reviews(self.sid, 0, self.notes)
        reviews.initialize_reviews()
        saved = reviews.read_reviews(self.sid)
        self.assertEqual(saved["notes"]["e"]["track_id"], 4)
        self.assertEqual(saved["notes"]["e"]["note"], "sample")
        self.assertEqual(self.file.read_bytes(), original)

    def test_live(self):
        sid = repo.create_session("live_camera")["session_id"]
        reviews.register_live(dict(self.report, session_id=sid))
        reviews.save_reviews(sid, 0, self.notes)
        self.assertFalse(reviews.read_reviews(self.sid)["notes"])
        self.assertEqual(reviews.read_reviews(sid)["revision"], 1)

    def test_stale_write(self):
        reviews.save_reviews(self.sid, 0, self.notes)
        with self.assertRaises(ValueError):
            reviews.save_reviews(self.sid, 0, self.notes)

    def test_foreign_event(self):
        with self.assertRaises(ValueError):
            reviews.save_reviews(self.sid, 0, {"foreign": self.notes["e"]})

    def test_correction(self):
        with self.assertRaises(ValueError):
            reviews.save_reviews(self.sid, 0, {"e": dict(decision="Corrected", note=" ")})

    def test_active(self):
        sid = repo.create_session("live_camera")["session_id"]
        repo.update_session(sid, status="processing")
        with self.assertRaises(ValueError):
            reviews.remove_run(sid, False)

    def test_scope(self):
        with self.assertRaises(ValueError):
            reviews.remove_run(self.sid, False)
        self.assertTrue(self.clip.exists())

    def test_selective_removal(self):
        sibling = reviews.UPLOAD_DIR/("2"*32+".mp4")
        sibling.write_bytes(b"keep")
        reviews.save_reviews(self.sid, 0, self.notes)
        reviews.remove_run(self.sid, True)
        self.assertFalse(self.file.exists() or self.clip.exists())
        self.assertTrue(sibling.exists())
        with self.assertRaises(KeyError):
            reviews.read_reviews(self.sid)

    def test_metadata_cannot_redirect(self):
        sid = repo.create_session("live_camera", metadata={"job_id": self.job})["session_id"]
        repo.update_session(sid, status="closed")
        reviews.remove_run(sid, False)
        self.assertTrue(self.clip.exists() and self.file.exists())
