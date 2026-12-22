import unittest
from scripts.validate_ml_split import check


class TestMLSplit(unittest.TestCase):
    def setUp(self):
        self.videos = [dict(file=n,sha256=n,status="decoded") for n in ("a","b")]
        self.rows = [dict(file=n,sha256=n,participants="p"+n,source_group=n,
                          split=s,type="real",permission="verified",labels="verified",
                          identity_review="verified",camera="front",lighting="bright",
                          occlusion="absent",movement="wrist")
                     for n,s in zip(("a","b"),("validation","test"))]

    def test_disjoint(self):
        self.assertEqual(check(self.videos,self.rows),[])

    def test_shared_person_in_group_clip(self):
        self.rows[1]["participants"]="pB;PA"
        self.assertTrue(check(self.videos,self.rows))

    def test_shared_recording(self):
        self.rows[1]["source_group"]="a"
        self.assertTrue(check(self.videos,self.rows))

    def test_missing_or_unverified(self):
        for field in ("participants","labels","permission","identity_review","split","camera","sha256"):
            self.assertTrue(check(self.videos,[self.rows[0],dict(self.rows[1],**{field:"unknown"})]))
        self.assertTrue(check(self.videos,self.rows[:1]))

    def test_shared_frame(self):
        self.videos[1]["shared_unique_frames"]={"a":1}
        self.assertTrue(check(self.videos,self.rows))

    def test_fixture(self):
        self.rows[1]["type"]="synthetic"
        self.assertTrue(check(self.videos,self.rows))

    def test_shared_hash(self):
        self.videos[1]["sha256"]=self.rows[1]["sha256"]="a"
        self.assertTrue(check(self.videos,self.rows))
