import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app.storage import session_repository as repo
from backend.app.storage import history as store


class SessionHistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for module, key, path in [(repo, 'SESSION_DB_PATH', self.root / 'test.db'),
                                  (store, 'RESULTS_DIR', self.root)]:
            replacement = patch.object(module, key, path)
            replacement.start()
            self.addCleanup(replacement.stop)
        repo.initialize_database()
        self.job = 'a' * 32
        self.sid = repo.create_session('uploaded_video', 'test.mp4',
                                       {'shared_session_id': 'ABC', 'job_id': self.job})['session_id']
        store.initialize_history()
        repo.update_session(self.sid, status='processing')
        self.folder = self.root / self.job
        self.folder.mkdir()
        for name in ['annotated_video.mp4', 'landmarks.csv', 'frame_summary.csv',
                     'posture_timeline.csv', 'movement.json']:
            (self.folder / name).write_bytes(b'test')

    def save(self, tracked=True):
        store.complete_upload(self.sid, self.job, {'processed_frames': 42}, tracked)

    def test_restart(self):
        self.save()
        store.initialize_history()
        saved = store.restore_upload(self.job)
        self.assertEqual(saved['metrics']['processed_frames'], 42)
        self.assertEqual(len(saved['files']), 5)
        self.assertEqual(store.history()[0]['shared_session_id'], 'ABC')

    def test_legacy_metadata_cannot_authorize_files(self):
        repo.update_session(self.sid, status='completed')
        self.assertIsNone(store.history()[0]['job_id'])
        self.assertIsNone(store.restore_upload(self.job))

    def test_missing_file(self):
        self.save()
        (self.folder / 'movement.json').unlink()
        self.assertTrue(store.history()[0]['missing_files'])
        self.assertIsNone(store.restore_upload(self.job))

    def test_single(self):
        self.save(False)
        self.assertNotIn('movement', store.restore_upload(self.job)['files'])

    def test_delete_cascades(self):
        self.save()
        repo.delete_session(self.sid)
        self.assertIsNone(store.restore_upload(self.job))
        self.assertEqual(store.history(), [])
        self.assertTrue(self.folder.exists())

    def test_live_metadata(self):
        repo.create_session('live_camera', metadata={'job_id': self.job})
        self.assertTrue(all(row['job_id'] is None for row in store.history()))

    def test_rollback(self):
        self.save()
        sid = repo.create_session('uploaded_video')['session_id']
        repo.update_session(sid, status='processing')
        with self.assertRaises(sqlite3.IntegrityError):
            store.complete_upload(sid, self.job, {}, True)
        self.assertEqual(repo.get_session(sid)['status'], 'processing')

    def test_invalid_id(self):
        with self.assertRaises(ValueError):
            store.complete_upload(self.sid, '../bad', {}, True)
