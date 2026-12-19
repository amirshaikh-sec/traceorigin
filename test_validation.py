import json,unittest
from pathlib import Path
from replay import validate,BASE
from benchmark import bench
from challenge import challenge
from auditlab import observe
from tempfile import TemporaryDirectory
from engine import snapshot

class Validation(unittest.TestCase):
    def setUp(self):
        self.d=json.loads((BASE/'sample/evidence.json').read_text())

    def test_original(self):
        self.assertEqual(len(validate(self.d)),18)
        self.assertEqual(sum(bool(r['changes']) for r in self.d['rows']),144)

    def test_corrupt_summary(self):
        self.d['summary'][0]['writes']=1
        with self.assertRaises(ValueError): validate(self.d)

    def test_missing_plan(self):
        self.d['plans'].pop()
        with self.assertRaises(ValueError): validate(self.d)

    def test_nested(self):
        with TemporaryDirectory() as folder:
            p=Path(folder)/'d'
            p.mkdir()
            (p/'x').write_bytes(b'x')
            self.assertEqual(list(snapshot(Path(folder))),['d/x'])

    def test_tradeoff(self):
        scores=bench(cycles=1,use_git=False)['scores']
        self.assertEqual(scores['snapshot_v02']['fn'],2)
        self.assertEqual(scores['combined_hint']['fp'],1)
        self.assertEqual(scores['combined_hint']['fn'],0)

    def test_exception_cleanup(self):
        with TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                with observe(folder):
                    raise ValueError()
            with observe(folder) as events:
                (Path(folder)/'x').touch()
            self.assertTrue(events)

    def test_randomized(self):
        self.assertEqual(challenge(123,8),challenge(123,8))
