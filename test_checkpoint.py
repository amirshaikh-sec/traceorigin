import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from review import review
from validation import probe
from engine import summarize
from challenge import challenge
from benchmark import bench

class Checkpoints(unittest.TestCase):
    def setUp(self):
        td=TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root=Path(td.name)
        self.file=self.root/'invoice'
        self.file.write_bytes(b'A')

    def test_read(self):
        with review(self.root) as out: self.file.read_bytes()
        self.assertEqual(out['status'],'quiet')

    def test_same(self):
        with review(self.root) as out: self.file.write_bytes(b'A')
        self.assertEqual(out['status'],'review')

    def test_failure(self):
        with review(self.root) as out:
            with self.assertRaises(FileExistsError): self.file.open("xb")
        self.assertEqual(out['status'],'review')

    def test_rename(self):
        with review(self.root) as out:
            p=self.root/'temporary'
            self.file.rename(p)
            p.rename(self.file)
        self.assertEqual(len(out['transitions']),2)

    def test_restore(self):
        with review(self.root) as out:
            self.file.write_bytes(b'B')
            self.file.write_bytes(b'A')
        self.assertEqual(len(out['transitions']),2)

    def test_ephemeral(self):
        with review(self.root) as out:
            p=self.root/'temporary'
            p.touch()
            p.unlink()
        self.assertEqual(out['status'],'change')

    def test_error_is_incomplete(self):
        with self.assertRaises(RuntimeError):
            with review(self.root) as out:
                raise RuntimeError('interrupted')
        self.assertEqual(out['status'],'incomplete')

    def test_wrong_folder(self):
        with self.assertRaises(ValueError):
            with review(self.file): pass

    def test_new_seed(self):
        self.assertEqual(challenge(6383,70)['scores']['checkpoint_v03']['accuracy'],1)

    def test_benchmark(self):
        self.assertEqual(bench(cycles=1,use_git=False)['scores']['checkpoint_v03']['accuracy'],1)

    def test_workload_limits(self):
        misses=[r['operation'] for r in probe() if r['expected']!=r['observed']['checkpoint_v03']]
        self.assertEqual(misses,['single_handle'])
