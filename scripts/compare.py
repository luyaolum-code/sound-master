"""Build an offline A/B player that references aligned recordings in place."""
import argparse
from fractions import Fraction
from html import escape
import math
import os
from pathlib import Path
from string import Template
from urllib.parse import quote
import wave


LABELS = {
    "en": dict(
        language="en", title="Mix comparison", before="Before", after="After",
        fx="Effects only", play="Play", pause="Pause", start="Start",
        loop="Loop section", seek="Position in seconds", cues="Cue points",
        note="Keep this page and its WAVs in the same relative locations.",
        error="Playback failed. Check the local WAV paths and browser support.",
        space="Space", toggle="Play / pause", switch="Switch mix", skip="Skip 1 s",
    ),
    "zh": dict(
        language="zh-CN", title="声音对照", before="调整前", after="调整后",
        fx="只听音效", play="播放", pause="暂停", start="开场",
        loop="循环本段", seek="播放位置（秒）", cues="动作定位",
        note="请保持此页与 WAV 文件的相对位置不变。",
        error="播放失败，请检查本地 WAV 文件的位置及浏览器支持情况。",
        space="空格", toggle="播放或暂停", switch="切换版本", skip="前后 1 秒",
    ),
}


def duration(path):
    """Check the final sample too, since a truncated WAV may have a valid header."""
    if path.suffix.lower() != ".wav" or not path.is_file():
        raise ValueError(f"Expected a WAV file · {path}")
    try:
        with wave.open(str(path), "rb") as audio:
            frames, rate = audio.getnframes(), audio.getframerate()
            if not frames or not rate or audio.getcomptype() != "NONE":
                raise ValueError(f"Expected nonempty PCM WAV · {path}")
            audio.setpos(frames - 1)
            if len(audio.readframes(1)) != audio.getnchannels() * audio.getsampwidth():
                raise ValueError(f"Truncated WAV · {path}")
            return Fraction(frames, rate)
    except (EOFError, wave.Error) as exc:
        raise ValueError(f"Invalid or unsupported PCM WAV · {path}") from exc


def relative_url(path, folder):
    try:
        relative = os.path.relpath(path, folder)
    except ValueError as exc:
        raise ValueError("Place the page and all WAVs on the same drive") from exc
    return "./" + quote(Path(relative).as_posix(), safe="/")


def build(before, after, output, *, fx=None, cue=(), title=None, lang="en"):
    """Return a new page path. User strings are confined to escaped HTML text nodes."""
    labels = LABELS[lang].copy()
    if title:
        labels["title"] = escape(title)
    output = Path(output).expanduser()
    if output.suffix.lower() not in (".html", ".htm"):
        raise ValueError("Choose an .html output path")
    folder = output.parent.resolve()
    files = [before, after] if fx is None else [before, after, fx]
    sources = [Path(f).expanduser().resolve(strict=True) for f in files]
    length = duration(sources[0])
    if any(duration(path) != length for path in sources[1:]):
        raise ValueError("WAV durations must match. Align their starts and ends first.")
    marks = {}
    for seconds, label in cue:
        t = float(seconds)
        if not math.isfinite(t) or not 0 <= t < float(length):
            raise ValueError(f"Cue must be within [0, {float(length)}) seconds")
        if t in marks or not label.strip():
            raise ValueError("Use unique cue times and nonempty labels")
        marks[t] = escape(label.strip())
    show_cues = bool(marks)
    marks.setdefault(0, labels["start"])
    buttons = "".join(
        f'<button data-at="{t}"><small></small><span>{label}</span></button>'
        for t, label in sorted(marks.items())
    )
    players = "".join(
        f'<audio preload="auto" src="{relative_url(path, folder)}"></audio>'
        for path in sources
    )
    template = Template(Path(__file__).with_suffix(".html").read_text(encoding="utf-8"))
    page = template.substitute(
        labels, seconds=float(length), players=players, buttons=buttons,
        hide_fx="hidden" if fx is None else "", hide_cues="" if show_cues else "hidden",
    )
    folder.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(page)
    return output


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Use local PCM WAVs with matching start and duration on the same drive. "
               "Keep the relative paths intact. Browser switching is for listening, "
               "not sample-accurate verification.",
    )
    parser.add_argument("before", metavar="BEFORE.wav")
    parser.add_argument("after", metavar="AFTER.wav")
    parser.add_argument("output", metavar="OUTPUT.html")
    parser.add_argument("--fx", metavar="FX.wav", help="Optional effects-only mix")
    parser.add_argument("--cue", nargs=2, action="append", default=[],
                        metavar=("SECONDS", "LABEL"), help="Start a loopable section (repeatable)")
    parser.add_argument("--title")
    parser.add_argument("--lang", choices=LABELS, default="en")
    try:
        print(build(**vars(parser.parse_args())))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
