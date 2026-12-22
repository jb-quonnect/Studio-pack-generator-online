"""Jauge de génération : proportionnelle au travail, temps restant estimé."""
import os
import unittest

from modules.pack_builder import PackBuilder, BuildOptions, TreeNode
from ui.progress import estimate_remaining, format_duration


class ProgressMathTest(unittest.TestCase):
    def test_format(self):
        self.assertEqual(format_duration(65), "1:05")
        self.assertEqual(format_duration(3725), "1 h 02 min")

    def test_estimate_waits_for_signal(self):
        self.assertIsNone(estimate_remaining(0.01, 10))
        self.assertIsNone(estimate_remaining(0.5, 1))
        self.assertAlmostEqual(estimate_remaining(0.25, 30), 90)


class BuilderWeightTest(unittest.TestCase):
    def test_weights_follow_file_size_and_progress_stays_in_range(self):
        import tempfile
        d = tempfile.mkdtemp()
        small, big = os.path.join(d, "a.mp3"), os.path.join(d, "b.mp3")
        open(small, "wb").write(b"0" * 1000)
        open(big, "wb").write(b"0" * 8_000_000)
        b = PackBuilder(BuildOptions())
        n_small = TreeNode(name="a", path=small, is_folder=False, audio_file=small)
        n_big = TreeNode(name="b", path=big, is_folder=False, audio_file=big)
        self.assertGreater(b._process_weight(n_big), 10 * b._process_weight(n_small))
        # un nœud sans voix fournie coûte une synthèse vocale
        self.assertGreater(b._nav_weight(n_small), 1.0)
        root = TreeNode(name="p", path=d, is_folder=True, children=[n_small, n_big])
        pw, nw, n, _ = b._plan(root)
        self.assertEqual(n, 3)
        self.assertGreater(pw, b._process_weight(n_big))
        seen = []
        b.options.progress_callback = lambda p, m: seen.append(p)
        b._total_weight, b._done_weight = pw + nw, 0
        for w in (pw, nw, 5):          # même en cas de dépassement, jamais > 0,99
            b._tick(1, "x", w)
        self.assertTrue(all(0 <= p <= 0.99 for p in seen), seen)
        self.assertEqual(seen, sorted(seen))


if __name__ == "__main__":
    unittest.main()
