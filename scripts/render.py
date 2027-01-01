"""Sample-aligned stereo cue rendering with one common output trim and no in-place writes."""
import csv
import json
import math
from pathlib import Path
import re
import tempfile
import wave

import numpy as np

from audio import SR, db, decode, meter, source
from resolve_audio import check, load_plan, rate

FIELDS = {"track", "file", "start", "frames", "source_s", "stream", "gain_db", "pan",
          "anchor_s", "hit_frame", "pan_points",
          "fade_in_ms", "fade_out_ms", "envelope_db", "tempo", "highpass_hz", "lowpass_hz",
          "eq", "pad", "label"}
BLOCK = SR * 4


def number(value, lo, hi):
    check(type(value) in (int, float) and math.isfinite(value) and lo <= value <= hi,
          f"{value!r} 不在 {lo} 至 {hi} 范围")
    return value


def stem_name(name):
    return re.sub(r'[\x00-\x1f\\/:*?"<>|]', "_", name)[:48].strip(" .") or "audio"


def sample(frame, fps):
    return round(frame * SR / fps)


def source_in(row, fps):
    """Match a measured source event to an absolute frame on the package clock."""
    if "anchor_s" not in row and "hit_frame" not in row:
        return number(row.get("source_s", 0), 0, 1e7)
    check("anchor_s" in row and "hit_frame" in row and "source_s" not in row,
          "Use anchor_s + hit_frame together, without source_s")
    check(number(row.get("tempo", 1), .25, 4) == 1,
          "Measure anchor_s on the final take after time stretching")
    hit, start = row["hit_frame"], row["start"]
    check(type(hit) is int and start <= hit < start + row["frames"],
          "hit_frame must be inside the cue [start, start + frames)")
    lead = sample(hit, fps) - sample(start, fps)
    offset = round(number(row["anchor_s"], 0, 1e7) * SR) - lead
    check(offset >= 0, "Not enough lead-in before anchor_s. Move start closer to hit_frame.")
    return offset / SR


def read_plan(plan):
    data = json.loads(plan.read_text(encoding="utf-8-sig"))
    check(isinstance(data, dict) and not set(data) - {"fps", "frames", "cues", "ceiling_dbtp", "fx_tracks"},
          "剪辑单只接受 fps、frames、cues 和可选 ceiling_dbtp、fx_tracks")
    fps, frames = rate(data["fps"]), data["frames"]
    check(type(frames) is int and frames > 0 and sample(frames, fps) * 6 < 2**32 - 64,
          "总帧数无效或单轨超出标准 WAV 容量")
    cues = data["cues"]
    check(isinstance(cues, list) and len(cues), "缺少 cues")
    names = {}
    for i, row in enumerate(cues, 1):
        check(isinstance(row, dict) and not set(row) - FIELDS, f"第 {i} 条有无效字段")
        name, a, n = row["track"], row["start"], row["frames"]
        check(isinstance(name, str) and name.strip() == name and name.isprintable() and name
              and names.setdefault(name.casefold(), name) == name, f"第 {i} 条轨名无效或大小写冲突")
        check(type(a) is int and type(n) is int and 0 <= a and n > 0 and a+n <= frames,
              f"第 {i} 条帧数无效或超出片长")
        check(type(row.get("pad", False)) is bool and isinstance(row.get("label", ""), str),
              f"第 {i} 条 pad 或 label 无效")
        check(not ("pan_points" in row and "pan" in row), "Choose pan or pan_points")
        source_in(row, fps)
        row["file"] = str((plan.parent / row["file"]).resolve(strict=True))
    fx = data.get("fx_tracks", [])
    if "fx_tracks" in data:
        check(isinstance(fx, list) and all(isinstance(t, str) for t in fx)
              and len(fx) == len(set(fx)) and set() < set(fx) < set(names.values()),
              "fx_tracks must name a nonempty, unique subset of tracks and leave at least one base track")
    return fps, frames, cues, number(data.get("ceiling_dbtp", -1), -30, 0), fx


def envelope(row, key, fps, length, lo, hi):
    values = row[key]
    check(isinstance(values, list) and values, f"{key} needs [frame, value] pairs")
    points = []
    for pair in values:
        check(isinstance(pair, list) and len(pair) == 2, f"Invalid {key} pair")
        frame, value = pair
        check(type(frame) is int and 0 <= frame <= row["frames"],
              f"{key} requires cue-relative integer frames")
        pos = sample(row["start"] + frame, fps) - sample(row["start"], fps)
        check(not points or pos > points[-1][0], f"{key} frames must increase")
        points.append((pos, number(value, lo, hi)))
    x, y = zip(*points)
    for a in range(0, length, BLOCK):
        b = min(a + BLOCK, length)
        yield slice(a, b), np.interp(np.arange(a, b), x, y)


def prepare(row, fps):
    a = row["start"]
    length = sample(a + row["frames"], fps) - sample(a, fps)
    tempo = number(row.get("tempo", 1), 0.25, 4)
    filters = ["aformat=sample_fmts=fltp:sample_rates=48000"]
    if tempo != 1:
        filters.append(f"rubberband=tempo={tempo}:pitch=1")
    for key in ("highpass", "lowpass"):
        if key+"_hz" in row:
            filters.append(f"{key}=f={number(row[key+'_hz'], 10, 23000)}")
    for freq, q, gain in row.get("eq", []):
        filters.append(f"equalizer=f={number(freq,10,23000)}:t=q:w={number(q,0.05,40)}:g={number(gain,-36,24)}")
    filters.append(f"atrim=end_sample={length}")
    args = source(row["file"], row.get("stream", 0), source_in(row, fps),
                  length * tempo / SR + (0.5 if tempo != 1 else 0.01))
    signal = decode(args, filters)
    if "hit_frame" in row:
        check(sample(row["hit_frame"], fps) - sample(a, fps) < len(signal),
              "anchor_s is outside the decoded recording, even if pad is enabled")
    pad = max(0, length - len(signal))
    check(pad <= 1 or row.get("pad", False),
          f"源音频不足，缺 {pad/SR:.6f} 秒。缩短剪辑、换源或显式允许补尾静音。")
    y = np.zeros((length, 2), dtype="<f4")
    y[:len(signal)] = signal[:length]
    gain = number(row.get("gain_db", 0), -120, 36)
    pan = number(row.get("pan", 0), -1, 1)
    y *= np.array([1-max(pan, 0), 1+min(pan, 0)]) * 10**(gain/20)
    if "pan_points" in row:
        for block, p in envelope(row, "pan_points", fps, length, -1, 1):
            y[block, 0] *= 1 - np.maximum(p, 0)
            y[block, 1] *= 1 + np.minimum(p, 0)
    if "envelope_db" in row:
        for block, env in envelope(row, "envelope_db", fps, length, -120, 36):
            y[block] *= (10 ** (env / 20))[:, None]
    for key, data in [("fade_in_ms", y), ("fade_out_ms", y[::-1])]:
        count = round(number(row.get(key, 0), 0, 1e7) * SR / 1000)
        check(count <= length, "淡化超过片段长度")
        if count:
            data[:count] *= np.linspace(0, 1, count, dtype=np.float32)[:, None]
    check(np.isfinite(y).all(), "处理后出现无效样本")
    return y, pad


def new_lanes(rows):
    # Preserve the requested logical stems while overlapping events get extra clip lanes.
    used = {r["track"].casefold() for r in rows}
    lanes = {}
    for row in sorted(rows, key=lambda r:r["start"]):
        name = row["track"]
        choices = lanes.setdefault(name, {name:0})
        slot = next((key for key, end in choices.items() if end <= row["start"]), None)
        if slot is None:
            n = len(choices)+1
            while f"{name} ({n})".casefold() in used:
                n += 1
            slot = f"{name} ({n})"
            used.add(slot.casefold())
        choices[slot] = row["start"] + row["frames"]
        row["group"], row["track"] = name, slot


def peak(signal):
    return max(abs(float(signal.min())), abs(float(signal.max())))


def sum_pcm(inputs, output, total):
    # Accumulate only intersecting ranges, with bounded memory even for aligned full stems.
    value = 0
    with output.open("wb") as sink:
        for a in range(0, total, BLOCK):
            b = min(a+BLOCK, total)
            block = np.zeros((b-a, 2), np.float64)
            for path, offset, length in inputs:
                x, y = max(a, offset), min(b, offset+length)
                if y > x:
                    data = np.fromfile(path, "<f4", count=(y-x)*2, offset=(x-offset)*8)
                    block[x-a:y-a] += data.reshape(-1, 2)
            value = max(value, peak(block))
            block.astype("<f4").tofile(sink)
    return value


def wav24(raw, path, factor):
    with raw.open("rb") as inp, wave.open(str(path), "wb") as wav:
        wav.setparams((2, 3, SR, 0, "NONE", ""))
        while True:
            chunk = np.fromfile(inp, "<f4", count=BLOCK*2)
            if not chunk.size:
                break
            pcm = np.rint(chunk.astype(np.float64) * (factor * 8388608))
            check(np.isfinite(pcm).all() and pcm.min() >= -8388608 and pcm.max() < 8388608, "24 位溢出")
            wav.writeframesraw(pcm.astype("<i4").view("u1").reshape(-1, 4)[:, :3].tobytes())


def save_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def write_cues(filename, rows, cues, fps):
    def cell(s):
        return "'" + s if isinstance(s, str) and s.lstrip().startswith(("=", "+", "-", "@")) else s
    with filename.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["片段", "落轨", "分组", "入帧", "出帧(不含)", "素材", "源入秒", "增益dB", "补尾样本数", "说明",
                    "源动作秒 anchor_s", "画面落点 hit_frame"])
        for row, cue in zip(rows, cues):
            w.writerow(map(cell, [row["path"], row["track"], row["group"], row["start"],
                                  row["start"]+row["frames"], Path(cue["file"]).name,
                                  source_in(cue, fps), cue.get("gain_db", 0),
                                  row["pad_samples"], cue.get("label", ""),
                                  cue.get("anchor_s", ""), cue.get("hit_frame", "")]))


def verify_review(pack, total):
    """Check the actual 24-bit outputs after rounding, one block at a time."""
    def pcm(wav, count):
        x = np.frombuffer(wav.readframes(count), dtype=np.uint8).reshape(-1, 3)
        check(len(x) == 2 * count, "Incomplete review audio")
        lo, mid, hi = x.astype(np.int32).T
        return lo + (mid << 8) + ((hi ^ 128) - 128) * 65536
    error = 0
    with (wave.open(str(pack / "mix.wav"), "rb") as mix,
          wave.open(str(pack / "review/base.wav"), "rb") as bed,
          wave.open(str(pack / "review/fx.wav"), "rb") as fx):
        for start in range(0, total, BLOCK):
            n = min(BLOCK, total - start)
            error = max(error, int(np.abs(pcm(mix, n) - pcm(bed, n) - pcm(fx, n)).max()))
    check(error <= 2, f"Base + FX differs from mix by {error} PCM units")
    return error


def render(plan, out):
    if out.exists():
        raise ValueError(f"输出目录已经存在，请另取版本名 · {out}")
    fps, frames, cues, ceiling, fx_tracks = read_plan(plan)
    total = sample(frames, fps)
    out.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(prefix="sl_", dir=out.parent) as scratch:
        temp = Path(scratch)
        pack = temp / "pack"
        (pack/"clips").mkdir(parents=True)
        (pack/"stems").mkdir()
        rows, stems, jobs, groups = [], [], [], {}
        maximum = 0
        for i, cue in enumerate(cues, 1):
            track, start, n = cue["track"], cue["start"], cue["frames"]
            try:
                y, pad = prepare(cue, fps)
            except (ValueError, OSError, RuntimeError, TypeError) as exc:
                raise ValueError(f"第 {i} 条 {track} · {exc}") from exc
            raw = temp / f"clip{i}.f32"
            y.tofile(raw)
            maximum = max(maximum, peak(y))
            label = cue.get("label", "").strip()
            suffix = "_" + stem_name(label) if label else ""
            path = f"clips/{i:04d}_{stem_name(track)}{suffix}.wav"
            jobs.append((raw, pack/path))
            groups.setdefault(track, []).append((raw, sample(start, fps), len(y)))
            rows.append(dict(track=track, path=path, start=start, frames=n, pad_samples=pad))
            del y
        new_lanes(rows)
        summed = []
        for i, (track, inputs) in enumerate(groups.items(), 1):
            raw = temp/f"stem{i}.f32"
            maximum = max(maximum, sum_pcm(inputs, raw, total))
            path = f"stems/{i:02d}_{stem_name(track)}.wav"
            jobs.append((raw, pack/path))
            stems.append(dict(track=track, path=path, start=0, frames=frames))
            summed.append((raw, 0, total))
        if fx_tracks:
            (pack/"review").mkdir()
            for name, is_fx in [("base", False), ("fx", True)]:
                raw = temp / f"{name}.f32"
                selected = [entry for track, entry in zip(groups, summed)
                            if (track in fx_tracks) == is_fx]
                maximum = max(maximum, sum_pcm(selected, raw, total))
                jobs.append((raw, pack/"review"/f"{name}.wav"))
        combined = temp/"mix.f32"
        maximum = max(maximum, sum_pcm(summed, combined, total))
        jobs.append((combined, pack/"mix.wav"))
        before = meter(["-f", "f32le", "-ar", SR, "-ac", 2, "-i", combined])
        tp = before["true_peak_dbtp"]
        strongest = max(db(maximum) if maximum else -200, tp if tp is not None else -200)
        trim = min(0.0, ceiling - 0.05 - strongest)
        for raw, path in jobs:
            wav24(raw, path, 10 ** (trim / 20))
        after = meter(source(pack/"mix.wav", 0))
        if after["true_peak_dbtp"] is not None:
            check(after["true_peak_dbtp"] <= ceiling, "实测混音真峰值超出所设上限")
        report = dict(fps=str(fps), frames=frames, samples=total, sample_rate=SR,
                      ceiling_dbtp=ceiling, common_trim_db=round(trim, 5),
                      mix="mix.wav", mix_meter=after, clips=rows, stems=stems)
        manifest = pack/"manifest.json"
        recipe = dict(fps=str(fps), frames=frames, ceiling_dbtp=ceiling, cues=cues)
        if fx_tracks:
            recipe["fx_tracks"] = fx_tracks
            report["review"] = dict(base="review/base.wav", fx="review/fx.wav", fx_tracks=fx_tracks,
                                    max_sum_error_lsb=verify_review(pack, total))
            # A revision can already have VO and score on the timeline.
            fx_manifest = pack/"fx_manifest.json"
            save_json(fx_manifest, dict(fps=str(fps), frames=frames, mix="review/fx.wav",
                      clips=[r for r in rows if r["group"] in fx_tracks],
                      stems=[s for s in stems if s["track"] in fx_tracks]))
            for mode in ("clips", "stems"):
                load_plan(fx_manifest, mode, 0)
        save_json(manifest, report)
        save_json(pack/"recipe.json", recipe)
        write_cues(pack/"cues.csv", rows, cues, fps)
        for mode in ("clips", "stems"):
            load_plan(manifest, mode, 0)
        pack.rename(out)
    return dict(manifest=str(out/"manifest.json"), clips=len(rows), stems=len(stems),
                padded_samples=sum(r["pad_samples"] for r in rows),
                common_trim_db=report["common_trim_db"], mix_meter=after)
