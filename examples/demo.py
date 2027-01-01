"""Render two five-second sync tests from deterministic noise and a single impulse."""
import argparse
from pathlib import Path
import sys
import wave

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audio
import compare
from render import render, save_json

SR, FPS = audio.SR, 25
FRAME = SR // FPS


def write_fixture(path, samples):
    with wave.open(str(path), "wb") as wav:
        wav.setparams((2, 2, SR, 0, "NONE", ""))
        wav.writeframes(np.rint(samples * 32767).astype("<i2").tobytes())


def fixtures(folder):
    rng = np.random.default_rng(50)
    # Filter independent noise to give the bed a soft stereo texture.
    noise = rng.standard_normal((5 * SR, 2))
    bed = np.column_stack([np.convolve(x, np.hanning(25), "same") for x in noise.T])
    write_fixture(folder / "room.wav", bed * (0.036 / bed.std()))

    # Leave 250 ms of silence before one short, damped mechanical transient.
    click = np.zeros(SR // 2)
    t = np.arange(SR // 4) / SR
    click[SR // 4:] = (0.14 * rng.uniform(-1, 1, t.size) * np.exp(-180 * t)
                       + 0.065 * np.cos(2 * np.pi * 2730 * t) * np.exp(-65 * t))
    click[SR // 4] = 0.4
    write_fixture(folder / "latch.wav", np.column_stack([click, click]))


def verify(folder):
    def read(version, file):
        return audio.decode(audio.source(folder / version / "stems" / file, 0))

    latch = read("ducked", "02_Latch.wav")
    hits = np.flatnonzero(latch[:, 0])
    if (latch.shape != (125 * FRAME, 2) or not hits.size or hits[0] != 50 * FRAME
            or not np.array_equal(latch, read("baseline", "02_Latch.wav"))):
        raise ValueError("The two latch stems must match and start sounding on frame 50.")
    a, b = (read(version, "01_Room.wav") for version in ("baseline", "ducked"))
    if not (np.array_equal(a[:46 * FRAME], b[:46 * FRAME])
            and np.array_equal(a[57 * FRAME:], b[57 * FRAME:])):
        raise ValueError("The room levels differ outside the ducking envelope.")
    impact = slice(49 * FRAME, 51 * FRAME)
    change = audio.db(np.linalg.norm(b[impact]) / np.linalg.norm(a[impact]))
    if abs(change + 4.5) > 0.01:
        raise ValueError("The room level should fall by 4.5 dB at the latch.")
    analysis = audio.inspect(argparse.Namespace(file=folder / "ducked/stems/02_Latch.wav",
                             stream=0, start=0, seconds=None, fps=FPS, no_rhythm=False))
    save_json(folder / "verification.json", dict(fps=FPS, frames=125, sample_rate=SR,
              first_sample=int(hits[0]), hit_frame=int(hits[0] // FRAME),
              hit_seconds=hits[0].item() / SR, room_change_db=change,
              detected_onset_frames=analysis["window"]["onset_frames"]))


def main(folder):
    if folder.exists():
        raise ValueError(f"Choose a new output directory. Already exists: {folder}")
    audio.ffmpeg()
    folder.mkdir(parents=True)
    fixtures(folder)
    room = dict(track="Room", file="room.wav", start=0, frames=125,
                fade_in_ms=60, fade_out_ms=120)
    # Keep the measured attack on frame 50. The renderer derives the 10 ms trim.
    latch = dict(track="Latch", file="latch.wav", start=44, frames=12, anchor_s=.25, hit_frame=50)
    for version in ("baseline", "ducked"):
        if version == "ducked":
            room["envelope_db"] = [[46, 0], [49, -4.5], [51, -4.5], [57, 0]]
        plan = folder / (version + ".json")
        save_json(plan, dict(fps=FPS, frames=125, cues=[room, latch], fx_tracks=["Latch"]))
        render(plan, folder / version)
    verify(folder)
    compare.build(folder / "baseline/mix.wav", folder / "ducked/mix.wav", folder / "compare.html",
                  fx=folder / "ducked/review/fx.wav", cue=[(1.5, "Latch · 扣合"), (2.6, "Tail · 余音")],
                  title="Frame 50 · 第 50 帧")
    print("Verified frame 50 at 2.000 s (sample 96000). The room dips by 4.5 dB.")
    print(f"Open {folder / 'compare.html'} to switch between A, B and the isolated latch.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for the A/B test")
    try:
        main(parser.parse_args().output.resolve())
    except (OSError, RuntimeError, ValueError, wave.Error) as exc:
        sys.exit(f"Demo failed: {exc}")
