# Place a sound package in DaVinci Resolve

[简体中文](../resolve.md) · [Home](../../README.md) · [Render a package](tools.md) · [Mix review](mixing.md)

The live connection uses the local Resolve scripting API on Windows. If the request only covers a review, audition or stem delivery, stop at the files. Before an authorized timeline edit, move the package to its permanent location. The project's Media Pool will reference those paths.

## Check the package and the timeline

Run the following in PowerShell from the project folder. Adjust the installed skill path and package name as needed.

```powershell
$sound = "$HOME/.agents/skills/sound-master/scripts/sound.ps1"
$package = './sound_01/manifest.json'
& $sound resolve $package --mode clips
& $sound resolve --inspect
```

- The first command checks local WAV format, sample counts, frame limits and overlaps offline. The default `clips` mode preserves individual edits. Choose `stems` to place full-length tracks. Use only one set. Playing the preview mix, stems and clips together will double the same material.
- The second command reads the active project and timeline without changing either. Match the names and IDs to the assignment. Check the start frame, duration, frame rate, sample rate and existing tracks. If the optional `edit-master` skill is available, its read-only inventory can also list existing edits.
- Package frames start at zero and use an inclusive in and exclusive out. Set `--offset` to a nonnegative whole-frame distance from the timeline start. The default is zero. To start at frame 90125 on a timeline beginning at 90000, use 125. For rates such as 29.97, use actual frame counts and account for drop-frame timecode. The entire package must fit inside the current timeline. Empty timelines cannot receive a package.

## Preflight the live target

Set `$projectName`, `$originalName` and `$originalId` to the verified project name, timeline name and timeline ID. Set `$newName` to an unused copy name. Keep the preflight and placement arguments identical except for the final write flag.

```powershell
$target = @('resolve', $package, '--mode', 'clips', '--offset', '0', '--live',
            '--project', $projectName, '--timeline', $originalName,
            '--timeline-id', $originalId, '--copy', $newName)
& $sound @target
```

Check that `$LASTEXITCODE` is zero, `status` is `live_ok` and the reported target is correct. Resolve any failure before proceeding. Only run the next line when the user has authorized an actual edit. Avoid switching projects, timelines or Media Pool bins during placement and keep other edits paused.

```powershell
& $sound @target --apply
```

The script duplicates the timeline, switches to the copy, appends stereo tracks named `SL · <track>` and imports the WAVs into the shared Media Pool. The source timeline stays in place. Existing audio remains on the copy and may play alongside the replacement score. The script leaves muting, bus routing, picture, media deletion and saving to the editor. Resolve Live Save may still be active.

## Verify placement and recover safely

- A status of `placed_and_checked` means the script read back media IDs, track numbers, clip positions and timeline bounds. It allows one sample of rounding error. Playback, mix approval and saving require separate checks.
- On the copy, review the first and last frames, sync points, doubled sound, bus routing and levels. Play through the edits with picture at normal speed. Carry the referenced WAVs when moving to another workstation. Processing in the rendered audio is baked in. Add editable volume automation and effects separately in Fairlight.
- Live placement expects a 48 kHz project and 24-bit stereo PCM WAVs. Import behavior, full source range and subframe timing depend on the installed SDK. If placement fails, stalls or drifts, the copy or Media Pool may already contain partial changes. Inspect the actual state before retrying. Avoid overwriting work or issuing a global undo. If Resolve is unavailable, deliver the offline-checked package with the intended offset.
