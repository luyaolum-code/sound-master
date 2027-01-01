# Inspect audio and render a sound package

[简体中文](../tools.md) · [Home](../../README.md) · [Score to picture](scoring.md) · [Resolve handoff](resolve.md)

## Check the local tools

Run `./setup.ps1` once from the repository root to install the local dependencies into `.venv`. The launcher discovers the bundled FFmpeg automatically. To try the workflow without your own recordings, run `./scripts/sound.ps1 demo ./sound-demo` from the same folder with a fresh output path.

For real projects, use PowerShell from the project folder and adjust the skill path if needed. Keep working media and exports outside the skill folder. The tools use NumPy and FFmpeg. Set `SHENLV_PYTHON` or `SHENLV_FFMPEG` to a full executable path to override local discovery. The optional runtime folder `SHENLV_RUNTIME` defaults to `~/.cache/sound-master`.

```powershell
$sound = "$HOME/.agents/skills/sound-master/scripts/sound.ps1"
& $sound doctor
& $sound inspect './music.wav' --fps 25 --out './beats.json'
& $sound inspect './rough_cut.mov' --stream 0 --start 12.5 --seconds 8 --no-rhythm
```

Check `$LASTEXITCODE` after each command. Investigate any nonzero value. Use a new path for `--out`. Omit it to print the report. Check the filter list in `doctor` for `loudnorm` when measuring or rendering and `rubberband` when changing speed.

## Read the measurements

- **Loudness.** Audio streams are zero-based. The default `--stream 0` selects the first audio stream. `--start` is measured in seconds from the file start. The input readings from FFmpeg's loudnorm filter cover the entire selected range, through the end by default. They report integrated LUFS, true peak in dBTP and loudness range in LU. The source stays unchanged. Very short or silent passages can yield null readings.
- **Stereo.** The `window` section covers up to the first 480 seconds of the selection. Correlation and the level change on mono fold-down use a 12 kHz stereo analysis copy. Channel conversion affects the results. Check a surround deliverable in its native layout.
- **Rhythm.** `onset_seconds` lists prominent attacks. `beat_seconds` estimates a regular grid between the first and last matching attacks and can include silent beats. Both start at zero relative to the analysis window. `--fps` adds rounded frame numbers. To place an event, add the analysis start, subtract the source in, account for playback speed and add the clip's timeline position in matching units.
- **Confidence.** A single steady pulse around 55–205 BPM needs at least five matching attacks. Weak evidence returns a null BPM. `confidence` scores match quality, grid coverage and timing jitter. `half_double_bpm` lists arithmetic alternatives. Check accents by ear and analyze tempo changes, pickups, free time or busy film mixes in shorter sections.

### Account for subframe timing

`beat_residual_ms` and `onset_residual_ms` give the detected time minus the rounded frame boundary. A positive value means the event comes later. At 25 fps, an attack at 0.250 s reads as frame 6 with +10 ms left over. To hit frame 50, place the clip at frame 44 and set `source_s` to 0.010. That leaves 0.240 s of lead-in. For a negative residual, count the whole frames preceding the source attack to keep the source in nonnegative. Verify critical events against the original waveform and by ear.

## Render from a cue sheet

This five-second example uses 25 fps. The buckle locks 0.36 s into the source. Place the cue at frame 45 and target frame 50. The renderer trims 0.16 s from the head so the lock lands two seconds in, while the ambience dips by 4 dB. Replace the filenames and timings with your own measurements. Save this as `cues.json` in UTF-8.

```json
{
  "fps": "25",
  "frames": 125,
  "ceiling_dbtp": -1,
  "fx_tracks": ["Foley"],
  "cues": [
    {"track":"Ambience","file":"media/snowfield.wav","start":0,"frames":125,"gain_db":-8,
     "fade_in_ms":60,"fade_out_ms":220,"envelope_db":[[0,0],[45,0],[49,-4],[53,-4],[62,0]]},
    {"track":"Foley","file":"media/buckle.wav","start":45,"frames":22,
     "anchor_s":0.36,"hit_frame":50,"gain_db":-2,"fade_out_ms":65,"label":"Buckle locks on frame 50"}
  ]
}
```

```powershell
& $sound render './cues.json' './sound_01'
& $sound resolve './sound_01/manifest.json' --mode clips
```

The second command runs offline and leaves Resolve untouched.

### Cue parameters

| Fields | Behavior |
| --- | --- |
| `fps`, `frames`, `cues` | Required. Use the exact rate, such as `"30000/1001"`, a positive whole-frame duration and at least one cue. |
| `track`, `file`, `start`, `frames` | Required for each cue. Paths can be absolute or relative to the plan. Count from frame zero. The out point is exclusive. The renderer rounds both absolute sample boundaries independently to prevent cumulative drift. Cues must fit the package. Add an optional `label` for handoff. |
| `stream`, `source_s`, `pad` | Stream index and source in seconds both default to zero. Leave enough source audio. A shortfall over one sample fails unless `"pad": true` allows trailing silence. No automatic looping. Output is stereo, so preserve surround channels or separate microphones in a dedicated workflow. |
| `tempo`, `highpass_hz`, `lowpass_hz`, `eq` | Rubber Band changes speed while preserving pitch. For example, 1.02 plays 2% faster. Edit at phrase boundaries first and recheck attacks after stretching. Each EQ entry gives frequency in Hz, Q and gain in dB, as in `"eq":[[2000,1,-2]]`. |
| `gain_db`, `pan` | Gain defaults to 0 dB. Balance ranges from −1 to 1. Negative values attenuate the right channel. |
| `anchor_s`, `hit_frame` | Use this pair in place of `source_s`. Measure the event in seconds from the source file start. Target a whole frame from package zero inside the cue. Keep `start` and `frames`. The renderer derives the trim on the 48 kHz clock. For insufficient lead-in, move the cue start toward the hit and check its end. Stretch first and remeasure if changing tempo. Check the resulting transient after decoding, resampling and filtering. |
| `pan_points` | Use instead of fixed `pan`. For a cart passing center at cue frame 15, use `[[0,-0.7],[15,0],[30,0.65]]`. Balance interpolates linearly between increasing cue-relative integer frames and holds the endpoints. Treat distance separately with level, tone and space. The balance is baked into the WAV. |
| `fx_tracks` | Optional top-level list of original track names. Includes their overlapping lanes. Leave at least one other group for the base. Omit for an effects-only plan where `mix.wav` already contains only effects. |
| `fade_in_ms`, `fade_out_ms` | Linear amplitude fades default to zero. Crossfade by overlapping two cues and fading each appropriately. Listen for a bump or dip where they meet. |
| `envelope_db` | Use increasing pairs of cue-relative integer frame and extra gain in dB. Gain interpolates linearly in dB and holds the nearest endpoint beyond the first or last key. Use it to make room for dialogue or an action. |
| `ceiling_dbtp` | Set once at the plan level. The internal mix ceiling defaults to −1 dBTP. Clip and stem sample peaks and the combined true peak determine a shared attenuation with a small safety margin. Quiet mixes receive no automatic boost. Check `common_trim_db` and `mix_meter`. Measure stem true peaks, later mixes and encoded outputs separately. |

## Compare at the same playhead

The example above ducks the ambience in both versions, so switching adds or removes the buckle. To hear the effect of the duck alone, run `demo`. It holds the buckle constant.

```powershell
$p = './sound_01'
& $sound compare "$p/review/base.wav" "$p/mix.wav" "$p/compare.html" --fx "$p/review/fx.wav" --cue 1.5 'Buckle' --cue 2.6 'Tail'
& $sound resolve "$p/fx_manifest.json" --mode clips
```

Open the local HTML and press 1, 2 or 3 for the base, full mix or isolated effects at the current position. Space toggles playback. Arrow keys skip a second. Repeat `--cue SECONDS LABEL` to start loopable sections. Supply any two aligned, equal-duration PCM WAVs and omit `--fx` for a two-way comparison. Use `--lang zh` for Chinese. Keep the page and WAVs on the same drive in their original relative locations. The page references the recordings in place. Use the browser for listening and verify exact sync separately.

## Hand off the package

Use a new output directory. Audio is 48 kHz, 24-bit stereo PCM WAV. Reserve disk space for temporary floating-point audio and final files. Work in sections on long projects.

| Output | Use |
| --- | --- |
| `mix.wav` | Preview of the cues in the plan. Existing timeline audio is absent unless included as a cue. |
| `clips/` | Trimmed individual sounds. Overlapping cues in one group receive separate lanes. |
| `stems/` | One full-length track per group, all starting together, with overlaps summed. |
| `manifest.json` | Placement data for the Resolve script and mix measurements. |
| `review/base.wav`, `review/fx.wav` | With `fx_tracks`, these use the same trim as the mix. The manifest records the maximum absolute error between their sum and the mix in `review.max_sum_error_lsb`. A difference over two 24-bit PCM units stops the render. |
| `fx_manifest.json` | With `fx_tracks`, this targets only FX clips or FX stems. Use it instead of the full manifest if the original base tracks are already present. Check existing gain and buses against the preview, especially if `common_trim_db` is nonzero. |
| `cues.csv` | In and out frames, source in, padding and labels for editorial review. |
| `recipe.json` | Processing settings and absolute source paths. Check paths before sharing externally. |

Keep the dry recordings. For revisions, adjust the recipe and render to a fresh directory. Deliver only the files requested. Read the [Resolve placement guide](resolve.md) before editing a live project.
