"""Picture sync and effects-only handoff using short PCM fixtures."""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest
import wave

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from render import SR, prepare, read_plan, render, sample, save_json, source_in, verify_review
from resolve_audio import rate, load_plan


class FoleyTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.plan = self.root / "test.json"
        self.out = self.root / "mix"
        self.pulse = self.root / "click.wav"
        self.bed = self.root / "room.wav"
        z = np.zeros((SR, 2), dtype="<i2")
        z[12000] = (12000, -8000)
        self.write(self.pulse, z)
        self.write(self.bed, np.full_like(z, 2600))
        self.cue = dict(file=str(self.pulse), track="Contact", start=3, frames=11,
                        hit_frame=8, anchor_s=.25, label="Latch")
        self.room = dict(file=str(self.bed), track="Room", start=0, frames=23)

    def write(self, path, signal):
        with wave.open(str(path), "wb") as wav:
            wav.setparams((2, 2, SR, 0, "NONE", ""))
            wav.writeframes(signal.tobytes())

    def test_sync_to_absolute_frame(self):
        for fps in map(rate, ("25", "30", "30000/1001", "60000/1001")):
            with self.subTest(rate=fps):
                y, pad = prepare(self.cue, fps)
                events = np.flatnonzero(y[:, 0])
                self.assertEqual([sample(8, fps) - sample(3, fps)], events.tolist())
                self.assertEqual(0, pad)
                self.assertEqual(len(y), sample(14, fps) - sample(3, fps))

    def test_legacy_and_rejected_anchors(self):
        fps = rate(30)
        self.assertEqual(source_in({"source_s": .37}, fps), .37)
        for updates in (dict(hit_frame=2), dict(hit_frame=14), dict(hit_frame=3.5),
                        dict(anchor_s=.01), dict(source_s=.1), dict(tempo=.95)):
            with self.assertRaises(ValueError):
                source_in(dict(self.cue, **updates), fps)
        for key in ("hit_frame", "anchor_s"):
            with self.assertRaises(ValueError):
                source_in({key: 0}, fps)
        with self.assertRaises(ValueError):
            prepare(dict(self.cue, anchor_s=1.04, pad=True), fps)

    def test_travel_and_gain(self):
        y, _ = prepare(dict(self.room, pan_points=[[0, -1], [5, 0], [10, 1]],
                            envelope_db=[[0, 0], [5, -6], [10, 0]]), rate(25))
        left, middle, right = y[0], y[9600], y[-1]
        self.assertGreater(left[0], 0)
        self.assertEqual(left[1], 0)
        self.assertEqual(right[0], 0)
        self.assertEqual(right[1], left[0])
        self.assertEqual(middle[0], middle[1])
        self.assertAlmostEqual(float(middle[0]/left[0]), 10**(-6/20), places=6)
        for pts in ([], [[1, .2], [1, .4]], [[-1, 0]], [[0, 1.1]], [[0, 0, 1]]):
            with self.assertRaises(ValueError):
                prepare(dict(self.room, pan_points=pts), rate(25))

    def test_fx_package(self):
        plan = dict(fps="30000/1001", frames=23, fx_tracks=["Contact"],
                    cues=[self.room, self.cue, dict(self.cue, hit_frame=9)])
        save_json(self.plan, plan)
        render(self.plan, self.out)
        manifest = json.loads((self.out/"manifest.json").read_text(encoding="utf8"))
        self.assertLessEqual(manifest["review"]["max_sum_error_lsb"], 2)
        for mode, expected in (("clips", 2), ("stems", 1)):
            _, _, tracks = load_plan(self.out/"fx_manifest.json", mode, 0)
            self.assertEqual(len(tracks), expected)
            self.assertFalse(any("Room" in name for name in tracks))
        self.assertEqual(read_plan(self.out/"recipe.json"), read_plan(self.plan))
        with (self.out/"cues.csv").open(encoding="utf-8-sig", newline="") as f:
            self.assertEqual(list(csv.reader(f))[2][-2:], ["0.25", "8"])
        with self.assertRaises(ValueError):
            render(self.plan, self.out)
        with (self.out/"review/fx.wav").open("r+b") as f:
            f.seek(-6, 2)
            f.write(bytes([0, 0, 16]))
        with self.assertRaises(ValueError):
            verify_review(self.out, manifest["samples"])

    def test_invalid_fx_groups_and_pan(self):
        for tracks in ([], ["Missing"], ["Room", "Contact"], ["Room", "Room"], "Room"):
            save_json(self.plan, dict(fps=25, frames=23, cues=[self.room, self.cue], fx_tracks=tracks))
            with self.assertRaises(ValueError):
                read_plan(self.plan)
        save_json(self.plan, dict(fps=25, frames=23,
                                  cues=[dict(self.room, pan=0, pan_points=[[0, 1]])]))
        with self.assertRaises(ValueError):
            read_plan(self.plan)

    def test_basic_package_without_fx_settings(self):
        save_json(self.plan, dict(fps=25, frames=23, cues=[self.room]))
        render(self.plan, self.out)
        self.assertTrue((self.out / "mix.wav").exists())
        self.assertFalse((self.out / "review").exists())
        self.assertFalse((self.out / "fx_manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
