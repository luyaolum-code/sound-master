![Sound Master · 声音大师 沈律](assets/cover.jpg)

<p align="center">
  <strong>English</strong> &nbsp;·&nbsp; <a href="README.zh-CN.md">简体中文</a> &nbsp; / &nbsp;
  <a href="#quick-start">Quick start</a> &nbsp;·&nbsp; <a href="#listen-at-frame-50">A/B demo</a> &nbsp;·&nbsp;
  <a href="https://github.com/luyaolum-code/sound-master/archive/refs/heads/main.zip">Download main</a> &nbsp;·&nbsp;
  <a href="https://github.com/luyaolum-code/sound-master/releases">Releases</a> &nbsp;·&nbsp; <a href="LICENSE">MIT</a>
</p>

# Sound Master for Codex

**Plan a score, sync Foley to picture, and hand off editable audio to DaVinci Resolve.** Sound Master combines an English and Chinese editing guide with local tools for beat detection, loudness measurement and multitrack rendering.

> **Try it in Codex**<br>
> $sound-master — I replaced the music and lost the sounds on set. Keep the voice and new score. Follow the cart across the room, sync the latch and leave space for the actor’s reaction. Let me compare the mix with and without effects. Give me just the missing sounds for Resolve.

## Rebuild the sounds behind a cut

Start with [the picture and the retained audio](references/en/design.md). Mark visible contact and inferred offscreen hits separately. Use [a cue sheet](references/en/tools.md) to align a measured attack to a picture frame and move stereo balance with the action. Choose effects groups with `fx_tracks` to get an isolated FX mix, a matching base and an effects-only placement list.

Open the local comparison page to hear the difference. Press **1** for A, **2** for B or **3** for FX. Loop the action with the playhead in place. To preserve an existing VO and score, use `fx_manifest.json` for [Resolve placement](references/en/resolve.md). The workflow keeps the source timeline and can save the checked copy without rendering video.

## Listen at frame 50

A latch clicks two seconds into a five-second shot. Can you make the click clearer without turning it up?

| | A · Original bed | B · Ducked bed |
| --- | --- | --- |
| Latch onset at 25 fps | Frame 50 · 2.000 s | Frame 50 · 2.000 s |
| Latch audio | Identical | Identical |
| Room tone at contact | Unchanged | −4.5 dB |
| Listen | `baseline/mix.wav` | `ducked/mix.wav` |

[Download the A/B demo from Releases](https://github.com/luyaolum-code/sound-master/releases/latest) or run the [example](examples/demo.py) below. Listen for the short dip around the click. Both versions use the same synthetic test signals. The script checks the first audible sample of the latch, compares the two latch stems and measures the change in the room tone.

## Quick start

For a first install on Windows, use PowerShell, Git and Python 3.10+ with `venv`. The setup script creates a local `.venv`, installs NumPy and an FFmpeg binary via `imageio-ffmpeg`, then checks the audio tools. The demo runs offline after setup. It needs no recording, model download or Resolve session.

```powershell
$skill = "$HOME/.agents/skills/sound-master"
git clone https://github.com/luyaolum-code/sound-master.git $skill
Set-Location -LiteralPath $skill
./setup.ps1
./scripts/sound.ps1 demo "$HOME/sound-demo"
```

Choose a new output folder for each run. Open `$HOME/sound-demo/compare.html` for the interactive demo and read `verification.json` for the sync measurements. To select a specific Python, run `./setup.ps1 -Python '<path to python.exe>'`. If you already have this skill, keep one installation and preserve your local changes before updating.

Use `$sound-master` in Codex. If it does not appear, restart Codex and check the [skill discovery paths](https://developers.openai.com/codex/skills/). The [editing guides](#field-guides) work without the Python setup.

## Work with your own cut

Run these commands from the skill directory. Replace the example paths with your own media and a [cue sheet](references/en/tools.md). The last command validates the package offline.

```powershell
./scripts/sound.ps1 inspect ./score.wav --fps 25 --out ./beats.json
./scripts/sound.ps1 render ./cues.json ./mix-01
./scripts/sound.ps1 resolve ./mix-01/manifest.json --mode clips
```

| Output | How to use it |
| --- | --- |
| `mix.wav` | Audition the full cue sheet in stereo at 48 kHz, 24 bit. |
| `clips/` | Move individual cues at their assigned frame positions. Overlaps get extra lanes. |
| `stems/` | Align every stem at the same start. Play these **or** the clips to avoid doubling. |
| `cues.csv` · `manifest.json` | Review source in-points, timeline positions and measured mix levels. |
| `recipe.json` | Revise and re-render locally. Check absolute media paths before sharing. |
| `review/` · `fx_manifest.json` | With `fx_tracks`, compare the base, full mix and effects, then add only the missing groups. |

For a plan with `fx_tracks`, run the following from the same directory. The page references the WAVs by relative path. Keep them together on the same drive.

```powershell
$p = './mix-01'
./scripts/sound.ps1 compare "$p/review/base.wav" "$p/mix.wav" "$p/compare.html" --fx "$p/review/fx.wav" --cue 1.5 'Latch'
./scripts/sound.ps1 resolve "$p/fx_manifest.json" --mode clips
```

## Field guides

| Editorial question | Guide |
| --- | --- |
| Where should the score start, build and fall away? | [Scoring and music edits](references/en/scoring.md) |
| Which sound sells the weight of a landing? | [Foley and perspective](references/en/design.md) |
| How do I keep a voice clear without losing momentum? | [Mix review](references/en/mixing.md) |
| Where is the transient relative to the nearest frame? | [Analysis and cue sheets](references/en/tools.md) |
| Can I lower the drums while keeping the bass? | [Four-stem separation](references/en/separate.md) |
| How do I preserve the original cut? | [Resolve preflight and placement](references/en/resolve.md) |

## Optional integrations

- **Sound** generates original instrumental music, ambience and effects when the host provides `audiogen:generate-audio`. The local scripts work with existing recordings.
- **Hybrid Demucs** requires a compatible PyTorch and torchaudio environment plus [model weights](https://download.pytorch.org/torchaudio/models/hdemucs_high_trained.pt). Separation is an estimate. Check for bleed and damaged transients.
- **DaVinci Resolve** requires the Windows scripting interface for live work. Writing needs both `--live` and `--apply` and targets a duplicate timeline. The media pool is shared. Effects rendered into WAVs are baked in. Audition the result in Fairlight.

## Verification and license

Run `./.venv/Scripts/python.exe -m unittest discover -s tests` for beat detection, transient sync, moving balance, FX packages, player generation and simulated Resolve placement. Use `./scripts/sound.ps1 doctor` to check FFmpeg and its filters. Verify audio placement on the actual project before delivery.

[MIT License](LICENSE) · © 2027 luyaolum-code. Third-party tools and model weights retain their own licenses.
