from unittest import TestCase, main
from scripts.benchmarks.front_raise.rules import detect, bilateral, elevation
from scripts.benchmarks.front_raise.events import counts, metrics


def points(a, b):
    d = {}
    for side, x, y in (("left", 0, a), ("right", 50, b)):
        d[side + "_shoulder"] = (x, 0)
        d[side + "_hip"] = (x, 60)
        d[side + "_wrist"] = (x + 35, y)
    return d


def block(values):
    return [[i, v] for i, v in enumerate(values)]


class Test(TestCase):
    def test_peak(self):
        self.assertGreaterEqual(bilateral(points(0, -5)), 90)

    def test_down(self):
        self.assertLess(bilateral(points(90, 86)), 30)

    def test_missing(self):
        self.assertIsNone(bilateral({}))

    def test_small(self):
        self.assertIsNone(elevation((0, 0), (0, 1), (1, 20)))

    def test_single(self):
        self.assertTrue(50 < bilateral(points(85, -10)) < 90)

    def test_one(self):
        self.assertEqual(detect([block([10] * 4 + [95] * 4 + [20] * 4)], 10, 1), [0.8])

    def test_partial(self):
        self.assertEqual(detect([block([10] * 4 + [95] * 5)], 10, 1), [])

    def test_id(self):
        self.assertEqual(
            detect([block([10] * 4 + [95] * 5), block([20] * 4)], 10, 1), []
        )

    def test_gap(self):
        self.assertEqual(
            detect([block([10] * 4 + [95] * 4 + [None] * 3 + [20] * 4)], 10, 1), []
        )

    def test_hold(self):
        self.assertEqual(detect([block([10] * 4 + [95] * 20 + [20] * 4)], 10, 1), [2.4])

    def test_no_rest(self):
        self.assertEqual(detect([block([10] * 4 + [95] * 4 + [40] * 10)], 10, 1), [])

    def test_spike(self):
        self.assertEqual(detect([block([10] * 4 + [95] + [20] * 4)], 10, 1), [])

    def test_match(self):
        self.assertEqual(counts([1, 2], [1.5])["tp"], 1)

    def test_no_outputs(self):
        self.assertIsNone(metrics([counts([1], [])])["precision"])


if __name__ == "__main__":
    main()
