"""Offline contract tests. No Resolve SDK is loaded."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import resolve_audio as bridge


class Item:
    def __init__(self, spec):
        self.spec = spec
        self.path = spec["mediaPoolItem"]

    def GetStart(self, sub=True): return self.spec["recordFrame"]
    def GetEnd(self, sub=True):
        with wave.open(str(self.path), "rb") as f:
            return self.GetStart() + f.getnframes()/1920
    def GetTrackTypeAndIndex(self): return ["audio", self.spec["trackIndex"]]
    def GetClipEnabled(self): return True
    def GetLeftOffset(self, sub=True): return 0
    def GetMediaPoolItem(self): return Media(self.path)


class Media(str):
    def GetClipProperty(self, key): return str(self)
    def GetUniqueId(self): return str(self)


class Timeline:
    def __init__(self, project, name):
        self.project = project
        self.name = name
        self.names = {1: "音频 1"}
        self.tracks = {1: []}
    def GetUniqueId(self): return "TL_" + self.name
    def GetName(self): return self.name
    def GetSettings(self): return {"timelineFrameRate": 25.0, "timelineSampleRate": "48000"}
    def GetStartFrame(self): return 90000
    def GetEndFrame(self): return 90375
    def GetStartTimecode(self): return "01:00:00:00"
    def GetTrackCount(self, t): return len(self.names)
    def GetTrackName(self, t, i): return self.names[i]
    def GetTrackSubType(self, t, i): return "stereo"
    def GetIsTrackEnabled(self, t, i): return self.project.active is self
    def GetIsTrackLocked(self, t, i): return False
    def DuplicateTimeline(self, name):
        copy = Timeline(self.project, name)
        self.project.timelines.append(copy)
        return copy
    def AddTrack(self, t, kind):
        assert self.name != "源" and t == "audio" and kind == "stereo"
        self.tracks[len(self.tracks)+1] = []
        self.names[len(self.names)+1] = "new"
        return True
    def SetTrackName(self, t, i, name):
        self.names[i] = name
        return True
    def GetItemListInTrack(self, t, i): return self.tracks[i]


class Fake:
    def __init__(self):
        self.active = Timeline(self, "源")
        self.timelines = [self.active]
        self.drift = False
        self.change_target = False
        self.writes = 0
        self.imports = []
        self.saves = []
    def GetCurrentProject(self): return self
    def GetName(self): return "测试"
    def GetUniqueId(self): return "P1"
    def GetTimelineByIndex(self, i): return self.timelines[i-1]
    def GetTimelineCount(self): return len(self.timelines)
    def GetCurrentTimeline(self): return self.active
    def SetCurrentTimeline(self, t):
        self.active = t
        return True
    def IsRenderingInProgress(self): return False
    def SaveProject(self):
        self.saves.append((self.active.GetName(), self.writes))
        return True
    def GetMediaPool(self): return self
    def ImportMedia(self, info):
        assert all(isinstance(p, str) and Path(p).is_absolute() for p in info)
        self.imports.append(info)
        if self.change_target:
            self.active = self.timelines[0]
        return [Media(path) for path in reversed(info)]
    def AppendToTimeline(self, info):
        spec = info[0]
        assert spec["mediaType"] == 2 and self.active is not self.timelines[0]
        if self.drift:
            spec["recordFrame"] += 1
        self.writes += 1
        item = Item(spec)
        self.active.tracks[spec["trackIndex"]].append(item)
        return [item]


class TestBridge(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.doc = {"fps": "25", "frames": 10, "mix": "mix.wav",
                    "clips": [{"track": "雪", "start": 3, "frames": 2, "path": "雪.wav"},
                              {"track": "雪", "start": 5, "frames": 2, "path": "雪.wav"},
                              {"track": "扣", "start": 4, "frames": 2, "path": "扣.wav"}],
                    "stems": [{"track": "雪", "start": 0, "frames": 10, "path": "整.wav"}]}
        for name, n in [("雪", 3840), ("扣", 3840), ("整", 19200), ("mix", 3840)]:
            self.make_wave(name, n)
        self.p = Fake()
        self.args = "--live --project 测试 --timeline 源 --timeline-id TL_源 --copy 声音版".split()

    def make_wave(self, name, n):
        with wave.open(str(self.root / (name + ".wav")), "wb") as f:
            f.setparams((2, 3, 48000, 0, "NONE", ""))
            f.writeframes(b"\x00" * n * 6)

    def command(self, *flags):
        path = self.root / "audio.json"
        path.write_text(json.dumps(self.doc), encoding="utf-8-sig")
        with patch("sys.argv", ["bridge", str(path), *flags]), patch.object(
                bridge, "connect", return_value=(self.p, self.p, self.p.active)) as conn:
            result = bridge.main()
            if "--live" not in flags:
                conn.assert_not_called()
            return result

    def test_offline(self):
        self.assertEqual(self.command()["status"], "offline_ok")
        self.assertEqual(self.command("--mode", "stems")["tracks"], {"SL · 雪": 1})
        self.assertRaises(ValueError, self.command, "--apply")
        self.assertRaises(ValueError, self.command, "--save")
        self.assertRaises(ValueError, self.command, *self.args, "--save")
        self.assertFalse(self.p.saves)

    def test_fractional(self):
        self.doc.update(fps="30000/1001", clips=[self.doc["clips"][0]])
        n = round(5*48000*1001/30000)-round(3*48000*1001/30000)
        self.make_wave("雪", n)
        self.assertEqual(self.command()["fps"], str(bridge.rate("29.97 DF")))
        self.make_wave("雪", n-1)
        self.assertRaises(ValueError, self.command)

    def test_invalid(self):
        for field, value in [("start", -1), ("start", 4), ("start", 9), ("path", "mix.wav"),
                             ("path", "../雪.wav"), ("frames", True), ("frames", 0)]:
            with self.subTest(field=field, value=value), patch.dict(self.doc["clips"][0], {field: value}):
                self.assertRaises(ValueError, self.command)
        path = self.root / "雪.wav"
        path.write_bytes(path.read_bytes()[:-6])
        self.assertRaises(ValueError, self.command)

    def test_live_and_apply(self):
        self.assertEqual(self.command(*self.args)["status"], "live_ok")
        self.assertEqual(len(self.p.timelines), 1)
        result = self.command(*self.args, "--apply", "--offset", "35")
        self.assertEqual(result["status"], "placed_and_checked")
        self.assertEqual(self.p.timelines[0].tracks, {1: []})
        self.assertEqual([x.GetStart() for x in self.p.active.tracks[2]], [90038, 90040])
        self.assertEqual(self.p.active.tracks[3][0].GetEnd(), 90041)
        self.assertEqual(self.p.writes, 3)
        self.assertEqual(len(self.p.imports), 1)
        self.assertEqual(len(self.p.imports[0]), 2)
        self.assertEqual([Path(x.path).name for x in self.p.active.tracks[2]], ["雪.wav", "雪.wav"])
        self.assertEqual(Path(self.p.active.tracks[3][0].path).name, "扣.wav")
        self.assertFalse(self.p.saves)
        self.assertNotIn("project_saved", result)
        self.p.active = self.p.timelines[0]
        self.assertRaises(ValueError, self.command, *self.args, "--apply")
        self.assertEqual(len(self.p.timelines), 2)

    def test_save_only_after_verification(self):
        result = self.command(*self.args, "--apply", "--save")
        self.assertTrue(result["project_saved"])
        self.assertEqual(self.p.saves, [("声音版", 3)])
        self.assertTrue(result["source"]["audio"][0]["enabled"])
        self.assertEqual(self.p.active.GetName(), "声音版")
        self.assertRaises(ValueError, bridge.snapshot, self.p, self.p.timelines[0])

    def test_save_failure(self):
        with patch.object(self.p, "SaveProject", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "保存未成功"):
                self.command(*self.args, "--apply", "--save")
        self.assertEqual(self.p.writes, 3)

    def test_incorrect_or_incomplete_import(self):
        a, b, c = [Media(str(self.root / (x + ".wav"))) for x in ("雪", "扣", "整")]
        for returned in ([a], [a, a], [b, c]):
            self.p = Fake()
            with self.subTest(returned=returned), patch.object(self.p, "ImportMedia", return_value=returned):
                self.assertRaises(RuntimeError, self.command, *self.args, "--apply", "--save")
                self.assertEqual(self.p.writes, 0)
                self.assertFalse(self.p.saves)

    def test_abort_on_bad_placement(self):
        for method, result in [("GetTrackTypeAndIndex", ["audio", 1]), ("GetClipEnabled", False),
                               ("GetMediaPoolItem", Media(str(self.root / "扣.wav"))),
                               ("GetLeftOffset", 1)]:
            self.p = Fake()
            with self.subTest(method=method), patch.object(Item, method, return_value=result):
                self.assertRaises(RuntimeError, self.command, *self.args, "--apply", "--save")
                self.assertEqual(self.p.writes, 1)
                self.assertFalse(self.p.saves)

    def test_recheck_source_while_active(self):
        select = self.p.SetCurrentTimeline
        def source_changed(t):
            if t is self.p.timelines[0]:
                t.names[1] = "外部变更"
            return select(t)
        with patch.object(self.p, "SetCurrentTimeline", side_effect=source_changed):
            with self.assertRaisesRegex(RuntimeError, "原时间线边界或音轨结构发生变化"):
                self.command(*self.args, "--apply", "--save")
        self.assertEqual(self.p.active.GetName(), "声音版")
        self.assertFalse(self.p.saves)

    def test_recheck_placement_before_save(self):
        select = self.p.SetCurrentTimeline
        def relink(t):
            if self.p.writes and t is not self.p.timelines[0]:
                t.tracks[2][0].path = str(self.root / "扣.wav")
            return select(t)
        with patch.object(self.p, "SetCurrentTimeline", side_effect=relink):
            with self.assertRaisesRegex(RuntimeError, "回读素材不符"):
                self.command(*self.args, "--apply", "--save")
        self.assertEqual(self.p.writes, 3)
        self.assertFalse(self.p.saves)

    def test_identity(self):
        for flag in ["--project", "--timeline", "--timeline-id", "--copy"]:
            self.assertRaises(ValueError, self.command, *self.args, flag, "源" if flag=="--copy" else "错误", "--apply")
        self.assertRaises(ValueError, self.command, *self.args, "--offset", "366", "--apply")
        self.assertEqual(len(self.p.timelines), 1)

    def test_abort_on_drift(self):
        self.p.drift = True
        self.assertRaises(RuntimeError, self.command, *self.args, "--apply")
        self.assertEqual(self.p.writes, 1)

    def test_abort_on_switch(self):
        self.p.change_target = True
        self.assertRaises(RuntimeError, self.command, *self.args, "--apply")
        self.assertEqual(self.p.writes, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
