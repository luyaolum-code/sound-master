"""Offline A/B page tests with synthetic silence and no browser dependency."""
from html.parser import HTMLParser
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import compare


def silence(path, frames=16000, rate=8000):
    with wave.open(str(path), "wb") as out:
        out.setparams((2, 3, rate, 0, "NONE", ""))
        out.writeframes(bytes(frames * 6))
    return path


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def select(self, name):
        return [attrs for tag, attrs in self.tags if tag == name]


class CompareTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        self.a = silence(folder / "A & B #100%.wav")
        self.b = silence(folder / "新版.wav", frames=32000, rate=16000)
        self.out = folder / "review" / "compare.html"

    def test_relative_media_and_optional_fx(self):
        fx = silence(self.a.parent / "FX.wav")
        result = compare.build(self.a, self.b, self.out, fx=fx, lang="zh",
                               cue=[("1.3", "尾音"), (0.7, "水滴")])
        self.assertEqual(self.out, result)
        page = Page(result)
        self.assertEqual(page.select("html")[0]["lang"], "zh-CN")
        sources = [a["src"] for a in page.select("audio")]
        self.assertEqual(len(sources), 3)
        for src, path in zip(sources, (self.a, self.b, fx)):
            self.assertTrue(src.startswith("./"))
            self.assertNotIn("#", src)
            self.assertTrue((result.parent / unquote(src)).samefile(path))
        self.assertEqual([float(b["data-at"]) for b in page.select("button")
                          if "data-at" in b], [0.0, 0.7, 1.3])
        self.assertEqual(list(result.parent.iterdir()), [result])

    def test_two_tracks_and_escaped_text(self):
        payload = '</title><script>alert(1)</script><img src="x" onerror="alert(1)">'
        page = Page(compare.build(self.a, self.b, self.out, title=payload,
                                  cue=[(0, payload)]))
        self.assertEqual(page.select("html")[0]["lang"], "en")
        self.assertEqual(len(page.select("audio")), 2)
        self.assertEqual(len(page.select("script")), 1)
        self.assertEqual(page.select("img"), [])
        self.assertFalse(any("onerror" in attrs for _, attrs in page.tags))
        self.assertEqual(sum("data-at" in b for b in page.select("button")), 1)
        self.assertIn("&lt;script&gt;", self.out.read_text(encoding="utf-8"))

    def test_validate_before_writing(self):
        bad = silence(self.a.parent / "short.wav", frames=15999)
        for args in [dict(fx=bad), dict(cue=[(2, "end")]), dict(cue=[(-1, "before")]),
                     dict(cue=[(float("nan"), "bad")]), dict(cue=[("inf", "bad")]),
                     dict(cue=[(1, "a"), ("1.0", "b")]), dict(cue=[(1, " ")])]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                compare.build(self.a, self.b, self.out, **args)
        bad.write_bytes(self.a.read_bytes()[:-1])
        with self.assertRaises(ValueError):
            compare.build(self.a, bad, self.out)
        with patch.object(compare.os.path, "relpath", side_effect=ValueError("drives")):
            with self.assertRaisesRegex(ValueError, "same drive"):
                compare.build(self.a, self.b, self.out)
        self.assertFalse(self.out.exists())

    def test_existing_files_are_preserved(self):
        compare.build(self.a, self.b, self.out)
        old_page = self.out.read_bytes()
        with self.assertRaises(FileExistsError):
            compare.build(self.b, self.a, self.out, title="Changed")
        self.assertEqual(old_page, self.out.read_bytes())
        with self.assertRaises(ValueError):
            compare.build(self.b, self.a, self.a)


if __name__ == "__main__":
    unittest.main()
