"""Offline Hybrid Demucs separation for a local, user-supplied music file."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import math
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

import numpy as np
import torch
import torchaudio


RUNTIME = Path(os.environ.get("SHENLV_RUNTIME", Path.home() / ".cache/sound-master"))
WEIGHTS = RUNTIME / "models/hdemucs_high_trained.pt"
SHA256 = "a004b2790d73ffeaa535db458a1a79b539dfdbafbccc31f275d07e632ebd7816"
SOURCES = ("drums", "bass", "other", "vocals")
RATE = 44100
DELIVERY = 48000
SEGMENT = 6 * RATE
OVERLAP = RATE


def load_model(device):
    digest = hashlib.sha256()
    with WEIGHTS.open("rb") as fp:
        for buf in iter(lambda: fp.read(1024 * 1024), b""):
            digest.update(buf)
        if digest.hexdigest() != SHA256:
            raise ValueError("模型文件校验失败")
        fp.seek(0)
        state = torch.load(fp, map_location="cpu", weights_only=True)
    model = torchaudio.models.hdemucs_high(sources=list(SOURCES))
    model.load_state_dict(state, strict=True)
    return model.eval().to(device)


def decode(ffmpeg, src, dst, rate, raw_rate=None):
    args = [str(ffmpeg), "-v", "error", "-nostdin", "-n", "-xerror",
            "-protocol_whitelist", "file,pipe"]
    if raw_rate:
        args += ["-f", "f32le", "-ac", "2", "-ar", str(raw_rate)]
    args += ["-i", str(src), "-map", "0:a:0", "-ac", "2", "-ar", str(rate),
             "-f", "f32le", str(dst)]
    subprocess.run(args, check=True)
    size = dst.stat().st_size
    if not size or size % 8:
        raise ValueError("解码结果为空或不完整")
    return size // 8


@torch.inference_mode()
def split(model, device, src, files, frames):
    # Each overlap is written once. Adjacent chunks' weights sum to one per sample.
    ramp = np.sin(np.linspace(0, np.pi / 2, OVERLAP, dtype=np.float32)) ** 2
    tail = None
    with ExitStack() as stack:
        readers = stack.enter_context(src.open("rb"))
        writers = [stack.enter_context(p.open("xb")) for p in files]
        for pos in range(0, frames, SEGMENT - OVERLAP):
            readers.seek(pos * 8)
            data = np.fromfile(readers, dtype="<f4", count=2 * SEGMENT).reshape(-1, 2)
            length = len(data)
            if not np.isfinite(data).all():
                raise ValueError("输入包含非有限数值")
            if np.any(data):
                x = torch.from_numpy(data.T.copy()).to(device)
                x = torch.nn.functional.pad(x, (0, max(0, 2 * RATE - length)))
                y = model(x[None])[0, :, :, :length].cpu().numpy()
                if not np.isfinite(y).all():
                    raise ValueError("模型输出包含非有限数值")
            else:
                y = np.zeros((len(files), 2, length), dtype=np.float32)
            if tail is not None:
                y[:, :, :OVERLAP] *= ramp
                y[:, :, :OVERLAP] += tail
            last = (pos + length == frames)
            n = length if last else length - OVERLAP
            for out, chunk in zip(writers, y):
                chunk[:, :n].T.copy().tofile(out)
            if last:
                break
            tail = y[:, :, n:] * (1.0 - ramp)
    if any(p.stat().st_size != frames * 8 for p in files):
        raise ValueError("重叠相加后的长度有误")


def blocks(paths, frames):
    with ExitStack() as stack:
        streams = [stack.enter_context(p.open("rb")) for p in paths]
        for pos in range(0, frames, DELIVERY):
            n = min(DELIVERY, frames - pos) * 2
            result = np.zeros((len(paths), n), dtype=np.float32)
            for row, stream in zip(result, streams):
                samples = np.fromfile(stream, dtype="<f4", count=n)
                row[:len(samples)] = samples
            yield result


def export(paths, frames, out):
    peak = 0.0
    for block in blocks(paths, frames):
        summed = block.sum(axis=0, dtype=np.float64)
        if not np.isfinite(summed).all():
            raise ValueError("重采样结果异常")
        peak = max(peak, float(np.max(np.abs(block))), float(np.max(np.abs(summed))))
    gain = min(1.0, (10 ** (-1 / 20) - 1e-6) / max(peak, 1e-12))
    with ExitStack() as stack:
        sinks = []
        for name in SOURCES:
            f = stack.enter_context((out / (name + ".wav")).open("xb"))
            wav = stack.enter_context(wave.open(f, "wb"))
            wav.setparams((2, 3, DELIVERY, frames, "NONE", "not compressed"))
            sinks.append(wav)
        for block in blocks(paths, frames):
            for row, wav in zip(block, sinks):
                pcm = np.rint(row * (gain * 8388608)).astype("<i4")
                wav.writeframesraw(pcm.view("u1").reshape(-1, 4)[:, :3].tobytes())
    return gain


def run(src, out, device):
    src = src.resolve(strict=True)
    if not src.is_file() or out.exists():
        raise ValueError("输入须为本地文件，输出须为新目录")
    local = sorted((RUNTIME / "imageio_ffmpeg/binaries").glob("ffmpeg*.exe"))
    ffmpeg = os.getenv("SHENLV_FFMPEG") or (local[-1] if local else shutil.which("ffmpeg"))
    if not ffmpeg:
        raise FileNotFoundError("找不到本地 FFmpeg")
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        torch.set_num_threads(min(torch.get_num_threads(), 8))
    model = load_model(device)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="demucs-", dir=out.parent) as tmp:
        td = Path(tmp)
        original, signal = td / "source.raw", td / "input.raw"
        frames = decode(ffmpeg, src, original, DELIVERY)
        if 6 * frames >= 2 ** 32 - 44:
            raise ValueError("单轨超过 WAV 容量，请分段处理")
        n = decode(ffmpeg, original, signal, RATE, DELIVERY)
        original.unlink()
        raw = [td / (name + ".raw") for name in SOURCES]
        split(model, device, signal, raw, n)
        signal.unlink()
        paths = [p.with_suffix(".48k") for p in raw]
        for before, after in zip(raw, paths):
            if abs(decode(ffmpeg, before, after, DELIVERY, RATE) - frames) > 2:
                raise ValueError("重采样后长度偏差超过两个样本")
            before.unlink()
        dest = td / "stems"
        dest.mkdir()
        gain = export(paths, frames, dest)
        report = {"source": str(src), "model": "HDEMUCS_HIGH_MUSDB_PLUS",
                  "device": device, "sample_rate": DELIVERY, "samples": frames,
                  "channels": 2, "bits": 24, "common_gain_db": 20 * math.log10(gain),
                  "stems": [s + ".wav" for s in SOURCES]}
        (dest / "separation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False),
                                              encoding="utf-8")
        dest.rename(out)  # Same volume, no replacement of existing directories on Windows.
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Separate music into four stems with Hybrid Demucs · 本地四轨分离")
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="New output directory · 新建输出目录")
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.input, args.out.resolve(), args.device), ensure_ascii=False))
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print("separate: " + str(exc), file=sys.stderr)
        sys.exit(1)
