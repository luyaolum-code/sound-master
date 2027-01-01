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

If the plan specifies `fx_tracks` and the base is already on the timeline, set `$package` to the adjacent `fx_manifest.json` and repeat the offline check to avoid duplicating VO or score.

## Preflight the live target

Set `$projectName`, `$originalName` and `$originalId` to the verified project name, timeline name and timeline ID. Set `$newName` to an unused copy name. Keep the same target arguments for preflight and placement.

```powershell
$target = @('resolve', $package, '--mode', 'clips', '--offset', '0', '--live',
            '--project', $projectName, '--timeline', $originalName,
            '--timeline-id', $originalId, '--copy', $newName)
& $sound @target
```

Check that `$LASTEXITCODE` is zero, `status` is `live_ok` and the reported target is correct. Resolve any failure before proceeding. For an authorized project delivery, use the following command to save the project after placement checks pass. Avoid switching projects, timelines or Media Pool bins during placement and keep other edits paused.

```powershell
& $sound @target --apply --save
```

The script duplicates the timeline and switches to the copy. It imports a list of unique absolute WAV paths into the shared Media Pool and matches the results by `File Path` in any return order. It appends stereo tracks named `SL · <track>`. If the copy already has picture, VO and a new score, import only the missing effects. Group them by what needs separate control, such as room tone, footsteps, props, food and water, motion or machinery. Existing tracks stay audible. When replacing music, handle the old score separately to avoid doubling.

Use `--save` only with `--live --apply`. It saves the entire current project, including any other pending edits. Omit `--save` if the editor wants to review placement before saving. Resolve Live Save may still be active. The script leaves routing and picture alone, deletes no media and never exports video. Handle any explicitly requested video export separately.

## Verify placement and recover safely

- The script briefly returns to the source timeline to verify its bounds and audio track layout, then reselects the copy. Some Resolve versions report every track on an inactive timeline as disabled, so each check runs with its timeline active.
- A status of `placed_and_checked` means the script read back media IDs and paths, enabled state, track numbers, source in points, clip positions and timeline bounds. It allows one sample of rounding error. Only `project_saved` set to `true` confirms that the save call succeeded. Report actual listening, project saving and exports separately.
- On the copy, review the first and last frames, sync points, doubled sound, bus routing and levels. Play through the edits with picture at normal speed. Carry the referenced WAVs when moving to another workstation. Processing in the rendered audio is baked in. Add editable volume automation and effects separately in Fairlight.
- Live placement expects a 48 kHz project and 24-bit stereo PCM WAVs. Import behavior, full source range and subframe timing depend on the installed SDK. If placement fails, stalls or drifts, the copy or Media Pool may already contain partial changes. Inspect the actual state before retrying. Avoid overwriting work or issuing a global undo. If Resolve is unavailable, deliver the offline-checked package with the intended offset.
