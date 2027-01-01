"""In-memory checks for onset and grid estimation. No external recordings."""
import json
import unittest
import numpy as np

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import rhythm


class PulseTests(unittest.TestCase):
    def analyze(self, x, sr=12000):
        result = rhythm.estimate(x, sr)
        json.dumps(result, allow_nan=False)
        self.assertTrue(0 <= result["confidence"] <= 1)
        return result

    def test_impulses(self):
        for sr, bpm in [(12000, 55), (12000, 60), (12000, 119.88),
                        (44100, 97.5), (48000, 128), (48000, 205)]:
            with self.subTest(sr=sr, bpm=bpm):
                t = np.arange(0.243, 15, 60 / bpm)
                x = np.zeros(17 * sr, dtype="f")
                x[np.rint(t * sr).astype(int)] = 0.7
                r = self.analyze(x, sr)
                np.testing.assert_allclose(r["onset_seconds"], t, atol=0.001)
                np.testing.assert_allclose(r["beat_seconds"], t, atol=0.001)
                self.assertAlmostEqual(r["bpm"], bpm, delta=0.05)
                self.assertGreater(r["confidence"], 0.9)

    def test_absent_pulse(self):
        t = np.arange(12000 * 8) / 12000
        rng = np.random.default_rng(9488)
        for x in ([], [0], [1], np.zeros(10000), np.eye(1, 120000, 40)[0],
                  rng.normal(size=len(t)), np.sin(2 * np.pi * 49.5 * t),
                  np.cos(2 * np.pi * 120 * t),
                  np.sin(2 * np.pi * 440 * t) * (t > 0.25) * (t < 6.25)):
            r = self.analyze(x)
            self.assertIsNone(r["bpm"])
            self.assertEqual(r["beat_seconds"], [])
            self.assertEqual(r["confidence"], 0)
            self.assertLessEqual(len(r["onset_seconds"]), 1)

    def test_weak_pickup_gaps_and_noise(self):
        sr = 12000
        rng = np.random.default_rng(84)
        x = rng.normal(scale=0.002, size=sr * 24)
        anchors = np.arange(0.36, 23, 0.5)
        x[int(sr * 0.11)] = 0.12
        for i, t in enumerate(anchors):
            if i in (7, 9, 17):
                continue
            start = round((t + rng.normal(scale=0.004)) * sr)
            noise = rng.normal(size=500) * np.exp(-np.arange(500) / 100.0)
            x[start:start + noise.size] += 0.4 * noise
        r = self.analyze(x)
        self.assertAlmostEqual(r["bpm"], 120, delta=0.3)
        np.testing.assert_allclose(r["beat_seconds"], anchors, atol=0.015)
        self.assertAlmostEqual(r["half_double_bpm"][0], 60, delta=0.3)
        self.assertAlmostEqual(r["half_double_bpm"][1], 240, delta=0.6)

    def test_irregular_events(self):
        x = np.zeros(12000 * 30)
        x[np.random.default_rng(55).choice(len(x), 60, replace=False)] = 1
        self.assertIsNone(self.analyze(x)["bpm"])

    def test_invalid(self):
        for x, sr in [(np.ones((10, 2)), 12000), ([np.nan], 12000), ([1], 0)]:
            with self.assertRaises(ValueError):
                rhythm.estimate(x, sr)


if __name__ == "__main__":
    unittest.main()
