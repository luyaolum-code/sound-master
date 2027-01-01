"""Local audio inspection and command dispatch for the film sound skill."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import wave

import numpy as np

SR = 48000


def ffmpeg():
    specified = os.getenv("SHENLV_FFMPEG")
    if specified:
        return str(Path(specified).resolve(strict=True))
    runtime = Path(os.environ.get("SHENLV_RUNTIME", Path.home() / ".cache/sound-master"))
    folder = runtime / "imageio_ffmpeg/binaries"
    local = sorted(folder.glob("ffmpeg*.exe"))
    exe = str(local[-1]) if local else shutil.which("ffmpeg")
    if not exe:
        try:
            import imageio_ffmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except (ImportError, RuntimeError) as exc:
            raise RuntimeError("FFmpeg missing. Run setup.ps1 or set SHENLV_FFMPEG. 找不到 FFmpeg。") from exc
    return exe


def run(*args, verbose=False):
    result = subprocess.run([ffmpeg(), "-hide_banner", "-nostdin", "-nostats",
                             "-v", "info" if verbose else "error", *map(str, args)],
                            capture_output=True)
    err = result.stderr.decode("utf-8", "replace")
    if result.returncode:
        raise RuntimeError(err[-1300:] or "FFmpeg 执行失败")
    return result.stdout, err


def source(path, stream, start=0, duration=None):
    p = Path(path).resolve(strict=True)
    if not p.is_file() or type(stream) is not int or stream < 0:
        raise ValueError("需要本地文件和非负音频流序号")
    if not math.isfinite(start) or start < 0 or (duration is not None and
                                               (not math.isfinite(duration) or duration <= 0)):
        raise ValueError("时间参数无效")
    return ["-xerror", "-protocol_whitelist", "file,pipe", "-ss", f"{start:.9f}",
            *(["-t", f"{duration:.9f}"] if duration is not None else []),
            "-i", p, "-map", f"0:a:{stream}", "-vn", "-sn", "-dn"]


def decode(args, filters=None, rate=SR, channels=2):
    data, _ = run(*args, *(["-af", ",".join(filters)] if filters else []),
                  "-ar", rate, "-ac", channels, "-f", "f32le", "pipe:1")
    audio = np.frombuffer(data, dtype="<f4").reshape(-1, channels)
    if len(audio) == 0 or not np.isfinite(audio).all():
        raise ValueError("解码为空或含无效样本，请检查音频流和入点。")
    return audio


def meter(args):
    _, log = run(*args, "-af", "loudnorm=print_format=json", "-f", "null", "-", verbose=True)
    matches = re.findall(r'\{\s*"input_i"[^{}]*\}', log, re.S)
    if not matches:
        raise ValueError("无法获得响度读数")
    values = json.loads(matches[-1])
    def read(key):
        v = float(values[key])
        return v if math.isfinite(v) else None
    return {"integrated_lufs": read("input_i"), "true_peak_dbtp": read("input_tp"),
            "lra_lu": read("input_lra")}


def db(ratio):
    return round(20 * math.log10(ratio), 3) if ratio > 0 else None


def inspect(args):
    # The meter sees the original channel layout. Only the rhythm and stereo
    # diagnostics use the bounded analysis excerpt.
    full = source(args.file, args.stream, args.start, args.seconds)
    report = {"file": str(args.file.resolve()), "audio_stream": args.stream,
              "start_seconds": args.start, "requested_seconds": args.seconds, **meter(full)}
    cap = 480
    window = source(args.file, args.stream, args.start, min(args.seconds or cap, cap))
    y = decode(window, rate=12000)
    l, r = y.T
    energy = np.einsum("ij,ij->j", y, y, dtype=np.float64)
    divisor = math.sqrt(float(energy[0] * energy[1]))
    corr = float(np.einsum("i,i->", l, r, dtype=np.float64)) / divisor if divisor else None
    mono = y.mean(axis=1)
    mono_energy = float(np.einsum("i,i->", mono, mono, dtype=np.float64))
    info = {"seconds": round(len(y) / 12000, 6), "cap_seconds": cap,
            "lr_correlation": round(corr, 4) if corr is not None else None,
            "mono_change_db": db(math.sqrt(mono_energy * 2 / energy.sum())) if energy.sum() else None,
            "mono_cancelled": bool(energy.sum() and not mono_energy)}
    if not args.no_rhythm:
        import rhythm
        use_louder = energy.sum() and mono_energy < 0.02 * energy.sum()
        signal = y[:, int(energy.argmax())] if use_louder else mono
        info["rhythm_input"] = "stronger_channel" if use_louder else "mono"
        info.update(rhythm.estimate(signal, 12000))
        if args.fps:
            from resolve_audio import rate
            fps = rate(args.fps)
            info["fps"] = str(fps)
            for key in ("beat", "onset"):
                times = info[key + "_seconds"]
                frames = [round(t * float(fps)) for t in times]
                info[key + "_frames"] = frames
                # Positive residual means the detected sound comes after the frame boundary.
                info[key + "_residual_ms"] = [round((t - f / float(fps)) * 1000, 4)
                                              for t, f in zip(times, frames)]
    report["window"] = info
    return report


def doctor():
    import rhythm
    import resolve_audio
    filters, _ = run("-filters")
    return dict(python=sys.executable, numpy=np.__version__, ffmpeg=ffmpeg(),
                version=run("-version")[0].decode().splitlines()[0],
                filters={f: bool(re.search(rb"\b" + f.encode() + rb"\b", filters))
                         for f in ["loudnorm", "rubberband", "equalizer", "highpass", "lowpass"]},
                rhythm=callable(rhythm.estimate), resolve_preflight=callable(resolve_audio.load_plan))


def main():
    parser = argparse.ArgumentParser(description="Sound Master · 声音大师。sound.ps1 also supports demo, compare, resolve, separate.")
    cmds = parser.add_subparsers(dest="action", required=True)
    cmds.add_parser("doctor", help="Check dependencies · 检查本机音频工具")
    probe = cmds.add_parser("inspect", help="Measure one audio stream · 分析音频或视频")
    probe.add_argument("file", type=Path)
    probe.add_argument("--stream", type=int, default=0, help="Audio stream, zero-based · 音频流从 0 起")
    probe.add_argument("--start", type=float, default=0, help="Start in seconds · 起点秒数")
    probe.add_argument("--seconds", type=float, help="Duration in seconds · 截取时长，默认到结尾")
    probe.add_argument("--fps", help="Frame rate for relative frame numbers · 输出相对帧号")
    probe.add_argument("--no-rhythm", action="store_true")
    probe.add_argument("--out", type=Path, help="Write a new JSON file · 新建 JSON 文件")
    make = cmds.add_parser("render", help="Render a mix, clips and stems · 分轨与试听总混")
    make.add_argument("plan", type=Path)
    make.add_argument("out", type=Path, help="New output directory · 新建输出目录")
    args = parser.parse_args()
    if args.action == "render":
        from render import render
        result = render(args.plan.resolve(strict=True), args.out.resolve())
    elif args.action == "inspect":
        result = inspect(args)
    else:
        result = doctor()
    report = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
    if getattr(args, "out", None) and args.action == "inspect":
        with args.out.open("x", encoding="utf-8") as f:
            f.write(report + "\n")
        print(args.out.resolve())
    else:
        print(report)


if __name__ == "__main__":
    sys.modules["audio"] = sys.modules[__name__]
    try:
        main()
    except (OSError, RuntimeError, ImportError, ValueError, KeyError, TypeError, ZeroDivisionError,
            OverflowError, EOFError, wave.Error) as exc:
        sys.exit(f"沈律 · {exc}")
