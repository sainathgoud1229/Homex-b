import unittest
from cascade import assign, ActiveFirst, PersonTracker, np


class TestCascade(unittest.TestCase):
    def test_priority(self):
        self.assertEqual(assign(np.array([[0.1], [0.2]]), [1, 0], 0.85), [(1, 0)])

    def test_recover(self):
        self.assertEqual(assign(np.array([[0.1], [1e6]]), [1, 0], 0.85), [(0, 0)])

    def test_disjoint(self):
        self.assertEqual(
            assign(np.array([[0.2, 0.3], [0.1, 0.4]]), [0, 3], 0.85), [(0, 0), (1, 1)]
        )

    def test_invalid(self):
        self.assertIsNone(ActiveFirst().update([dict(bbox=None)])[0]["track_id"])

    def test_missing(self):
        t = ActiveFirst()
        t.update([dict(bbox=[0, 0, 30, 50])])
        t.update([])
        self.assertEqual(
            t.update([dict(bbox=[0, 0, 30, 50])])[0]["track_state"], "recovered"
        )

    def test_expiry(self):
        t = ActiveFirst(max_missed_frames=0)
        t.update([dict(bbox=[0, 0, 30, 50])])
        t.update([])
        self.assertEqual(t.update([dict(bbox=[0, 0, 30, 50])])[0]["track_id"], 2)

    def test_no_gap(self):
        a, b = ActiveFirst(), PersonTracker()
        for k in range(10):

            def boxes():
                return [dict(bbox=[j + k, 0, j + 25 + k, 40]) for j in (0, 150)]

            self.assertEqual(a.update(boxes()), b.update(boxes()))

    def test_reset(self):
        t = ActiveFirst()
        t.update([])
        t.reset()
        self.assertEqual(t.frame_index, 0)
