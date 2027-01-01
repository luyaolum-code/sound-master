"""Validate a rendered audio manifest. Write only to a freshly duplicated Resolve timeline."""
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import sys
import wave


def check(condition, message):
    if not condition:
        raise ValueError(message)


def rate(value):
    fps = Fraction(str(value).strip().upper().removesuffix("DF").strip())
    check(0 < fps <= 1000, f"无效帧率 {value}")
    for n in (24000, 30000, 48000, 60000, 120000):
        if abs(fps - Fraction(n, 1001)) < 0.00051:
            return Fraction(n, 1001)
    return Fraction(24000, 1001) if fps == Fraction("23.98") else fps


def wav_check(path, samples):
    with wave.open(str(path), "rb") as f:
        check((f.getframerate(), f.getnchannels(), f.getsampwidth(), f.getcomptype()) ==
              (48000, 2, 3, "NONE"), f"需要 48 kHz / 24 bit 双声道 PCM WAV · {path}")
        check(f.getnframes() == samples, f"长度不符 · {path} 预期 {samples}，实际 {f.getnframes()} 样本")
        f.setpos(samples - 1)
        check(len(f.readframes(1)) == 6, f"WAV 内容不完整 · {path}")


def load_plan(filename, mode, offset):
    manifest = Path(filename).resolve(strict=True)
    data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    fps, frames = rate(data["fps"]), data["frames"]
    check(type(frames) is int and frames > 0 and offset >= 0, "帧数或偏移无效")
    rows = data[mode]
    check(isinstance(rows, list) and rows, f"没有可用的 {mode}")
    root = manifest.parent
    mix = (root / data.get("mix", "mix.wav")).resolve()
    tracks = {}
    for row in rows:
        name, start, length = row["track"], row["start"], row["frames"]
        check(isinstance(name, str) and name.isprintable() and name.strip(), "轨道名称无效")
        check(type(start) is int and type(length) is int and start >= 0 and length > 0
              and start + length <= frames, f"{name} 片段越界或非整帧")
        if mode == "stems":
            check(start == 0 and length == frames, f"{name} 整轨必须覆盖全长")
        rel = Path(row["path"])
        check(not rel.anchor and ".." not in rel.parts, "只允许包内相对路径")
        path = (root / rel).resolve(strict=True)
        check(path.is_relative_to(root) and path.is_file() and path.suffix.lower() == ".wav",
              f"不是包内 WAV · {path}")
        check(path.name.casefold() != "mix.wav" and path != mix and
              not (mix.is_file() and path.samefile(mix)), "不可将总混与分轨叠加")
        samples = round((start + length) * 48000 / fps) - round(start * 48000 / fps)
        wav_check(path, samples)
        track = "SL · " + name.strip()
        tracks.setdefault(track, []).append((start + offset, length, path))
    check(len({s.casefold() for s in tracks}) == len(tracks), "轨名仅大小写不同")
    for name, parts in tracks.items():
        parts.sort()
        for (a, n, _), (b, _, _) in zip(parts, parts[1:]):
            check(a + n <= b, f"{name} 片段重叠，请拆成子轨或改用 stems")
    return fps, frames, tracks


def connect():
    modules = (Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) /
               "Blackmagic Design/DaVinci Resolve/Support/Developer/Scripting/Modules")
    check((modules / "DaVinciResolveScript.py").is_file(), "未找到本机 Resolve SDK")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(modules))
    import DaVinciResolveScript as sdk
    app = sdk.scriptapp("Resolve")
    check(app, "无法连接 Resolve，请检查程序及本地脚本设置")
    manager = app.GetProjectManager()
    project = manager.GetCurrentProject()
    check(project, "没有已打开的工程")
    timeline = project.GetCurrentTimeline()
    check(timeline, "没有已打开的时间线")
    return manager, project, timeline


def snapshot(project, tl):
    # Some Resolve versions return False for every track on inactive timelines.
    current = project.GetCurrentTimeline()
    check(current and current.GetUniqueId() == tl.GetUniqueId(), "只能检查当前活动时间线")
    settings = tl.GetSettings()
    sr = settings.get("timelineSampleRate") or project.GetSettings().get("timelineSampleRate")
    return dict(project=project.GetName(), project_id=project.GetUniqueId(),
                timeline=tl.GetName(), timeline_id=tl.GetUniqueId(),
                fps=str(rate(settings["timelineFrameRate"])), sample_rate=int(sr) if sr else None,
                start=tl.GetStartFrame(), end=tl.GetEndFrame(), start_tc=tl.GetStartTimecode(),
                audio=[dict(index=i, name=tl.GetTrackName("audio", i),
                            format=tl.GetTrackSubType("audio", i),
                            locked=tl.GetIsTrackLocked("audio", i),
                            enabled=tl.GetIsTrackEnabled("audio", i))
                       for i in range(1, tl.GetTrackCount("audio") + 1)])


def target_check(args, project, info, fps, frames, tracks):
    check(info["project_id"] and info["timeline_id"], "无法确认 Resolve 工程或时间线 ID")
    check(args.project == info["project"] and args.timeline == info["timeline"],
          "当前工程或时间线与指定名称不符")
    if args.timeline_id:
        check(args.timeline_id == info["timeline_id"], "时间线 ID 已变化")
    names = [project.GetTimelineByIndex(i).GetName().strip().casefold()
             for i in range(1, project.GetTimelineCount() + 1)]
    check(names.count(args.timeline.strip().casefold()) == 1, "原时间线名称有歧义")
    check(args.copy.isprintable() and args.copy.strip() == args.copy and args.copy.casefold()
          not in names, "副本名称无效或已存在，先检查之前的操作")
    check(rate(info["fps"]) == fps and info["sample_rate"] == 48000, "帧率或工程采样率不匹配")
    check(args.offset + frames <= info["end"] - info["start"], "音频包超出当前时间线范围")
    existing = {t["name"].strip().casefold() for t in info["audio"]}
    check(not any(t.casefold() in existing for t in tracks), "已存在同名声音轨，避免重复铺轨")


def media_path(clip):
    value = clip.GetClipProperty("File Path")
    check(value and Path(value).is_absolute(), "媒体池未返回有效的绝对路径")
    return Path(value).resolve(strict=True)


def import_wavs(pool, tracks):
    # Resolve can return clips in a different order. One WAV can be used many times.
    paths = {path for parts in tracks.values() for _, _, path in parts}
    result = pool.ImportMedia([str(path) for path in sorted(paths)])
    check(result and len(result) == len(paths), "媒体池导入数量不符")
    media = {}
    ids = set()
    for clip in result:
        path, media_id = media_path(clip), clip.GetUniqueId()
        check(path in paths and path not in media and media_id and media_id not in ids,
              f"导入的媒体路径或 ID 错误或重复 · {path}")
        media[path] = clip
        ids.add(media_id)
    return media


def apply_plan(manager, project, source, info, copy_name, tracks, save=False):
    def active(uid):
        p = manager.GetCurrentProject()
        check(p and p.GetUniqueId() == info["project_id"], "当前工程发生切换")
        current = p.GetCurrentTimeline()
        check(current and current.GetUniqueId() == uid, "当前时间线发生切换")
        check(not p.IsRenderingInProgress(), "工程正在渲染")

    active(info["timeline_id"])
    copy = source.DuplicateTimeline(copy_name)
    check(copy and copy.GetName() == copy_name, "无法确认新副本")
    uid = copy.GetUniqueId()
    check(uid and uid != info["timeline_id"], "副本 ID 无效")
    if project.GetCurrentTimeline().GetUniqueId() != uid:
        active(info["timeline_id"])
        check(project.SetCurrentTimeline(copy), "无法切换到副本")
    active(uid)
    before = snapshot(project, copy)
    check(all(before[k] == info[k] for k in ("fps", "sample_rate", "start", "end", "audio")),
          "副本参数与源时间线不符")
    pool = project.GetMediaPool()
    active(uid)
    media = import_wavs(pool, tracks)
    base = info["start"]
    first = len(info["audio"]) + 1
    tolerance = float(rate(info["fps"]) / 48000) + 1e-6

    def verify(item, row, index):
        start, length, path = row
        actual = item.GetMediaPoolItem()
        check(actual and actual.GetUniqueId() == media[path].GetUniqueId()
              and media_path(actual) == path, f"回读素材不符 · A{index} · {path.name}")
        check(item.GetClipEnabled() and list(item.GetTrackTypeAndIndex()) == ["audio", index] and
              abs(item.GetLeftOffset(True)) <= tolerance and
              abs(item.GetStart(True) - (base + start)) <= tolerance and
              abs(item.GetEnd(True) - (base + start + length)) <= tolerance,
              f"回读启用状态、轨位或帧位不符 · A{index} · {path.name}")

    for i, (name, parts) in enumerate(tracks.items(), first):
        active(uid)
        check(copy.GetTrackCount("audio") == i - 1 and copy.AddTrack("audio", "stereo")
              and copy.GetTrackCount("audio") == i and copy.GetTrackSubType("audio", i) == "stereo"
              and copy.GetItemListInTrack("audio", i) == [], f"新增立体声轨 A{i} 失败")
        check(copy.SetTrackName("audio", i, name) and copy.GetTrackName("audio", i) == name,
              f"轨道命名失败 · A{i}")
        for row in parts:
            start, _, path = row
            active(uid)
            # Each WAV is already trimmed. Use its full source range, preserving fractional ends.
            items = pool.AppendToTimeline([dict(mediaPoolItem=media[path], mediaType=2,
                                               trackIndex=i, recordFrame=base + start)])
            check(items and len(items) == 1, f"落轨失败 · {path}")
            verify(items[0], row, i)
    active(uid)
    # Check the source while it is active, then verify the copy again before saving.
    check(project.SetCurrentTimeline(source), "无法切回原时间线核对")
    try:
        active(info["timeline_id"])
        check(snapshot(project, source) == info, "原时间线边界或音轨结构发生变化")
    finally:
        active(info["timeline_id"])
        check(project.SetCurrentTimeline(copy), "无法切回声音副本")
    active(uid)
    for i, (name, parts) in enumerate(tracks.items(), first):
        items = sorted(copy.GetItemListInTrack("audio", i), key=lambda x: x.GetStart(True))
        check(copy.GetTrackName("audio", i) == name and len(items) == len(parts)
              and copy.GetIsTrackEnabled("audio", i) and copy.GetTrackSubType("audio", i) == "stereo",
              f"A{i} 回读异常")
        for item, row in zip(items, parts):
            verify(item, row, i)
    final = snapshot(project, copy)
    check(final["timeline"] == copy_name and final["timeline_id"] == uid
          and all(final[k] == info[k] for k in ("project_id", "fps", "sample_rate", "start", "end", "start_tc"))
          and final["audio"][:first-1] == info["audio"]
          and len(final["audio"]) == first - 1 + len(tracks), "时间线边界或轨道结构发生变化")
    active(uid)
    if save:
        check(manager.SaveProject(), "已核对副本，但工程保存未成功")
    return final


def main():
    p = argparse.ArgumentParser(description="Offline preflight by default. 只有 --live --apply 才写入副本。",
                                allow_abbrev=False)
    p.add_argument("manifest", nargs="?")
    p.add_argument("--mode", choices=("clips", "stems"), default="clips")
    p.add_argument("--offset", type=int, default=0, help="Frames from timeline start · 离时间线首帧的偏移")
    for flag in ("inspect", "live", "apply"):
        p.add_argument("--" + flag, action="store_true")
    p.add_argument("--save", action="store_true",
                   help="Save the project after verified placement · 仅在 --live --apply 核查通过后保存工程")
    for key in ("project", "timeline", "timeline-id", "copy"):
        p.add_argument("--" + key)
    args = p.parse_args()
    check(not args.save or (args.live and args.apply), "--save 必须配合 --live --apply")
    if args.inspect:
        check(not (args.manifest or args.live or args.apply), "--inspect 单独使用")
        return snapshot(*connect()[1:])
    check(args.manifest, "请指定 manifest.json 或 --inspect")
    check(args.live or not (args.apply or args.project or args.timeline or args.timeline_id or args.copy),
          "在线参数必须配合 --live")
    fps, frames, tracks = load_plan(args.manifest, args.mode, args.offset)
    report = dict(status="offline_ok", mode=args.mode, fps=str(fps), frames=frames,
                  offset=args.offset, tracks={k: len(v) for k, v in tracks.items()})
    if args.live:
        check(args.project and args.timeline and args.copy, "在线请指定 --project、--timeline 和 --copy")
        manager, project, source = connect()
        info = snapshot(project, source)
        target_check(args, project, info, fps, frames, tracks)
        report.update(status="live_ok", source=info, target=args.copy)
        if args.apply:
            try:
                report["result"] = apply_plan(manager, project, source, info, args.copy, tracks, args.save)
            except Exception as exc:
                raise RuntimeError(f"{exc}。副本或媒体池可能已有改动，先读回核对，勿直接重跑") from exc
            report["status"] = "placed_and_checked"
            if args.save:
                report["project_saved"] = True
    return report


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        print(json.dumps(main(), ensure_ascii=False))
    except Exception as exc:
        sys.exit(f"resolve_audio · {type(exc).__name__} · {exc}")
