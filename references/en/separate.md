# Split a music mix into four stems

[简体中文](../separate.md) · [Home](../../README.md) · [Music editing](scoring.md) · [Mix review](mixing.md)

Use this for a supplied mix when you need to lower vocals, adjust drums or bass, or build a transition from separate layers. Prefer the original stems when available. Check the source first. A finished film mix can send dialogue, effects and location sound into the wrong stem.

## Prepare the model

Use compatible versions of PyTorch and torchaudio with Hybrid Demucs support. The 2.7.0 pair was tested. Set `SHENLV_SEPARATE_PYTHON` to the path of a dedicated Python executable if needed. Place the [PyTorch model weights](https://download.pytorch.org/torchaudio/models/hdemucs_high_trained.pt) at `models/hdemucs_high_trained.pt` inside `SHENLV_RUNTIME`, which defaults to `~/.cache/sound-master`. The script verifies the model before offline inference. If verification fails, check the downloaded file and its source.

## Run from the project folder

Adjust the skill path if you installed elsewhere. Replace the source file and choose a new output folder. Allow roughly 170 MB of free space per minute of music on the output drive.

```powershell
$sound = "$HOME/.agents/skills/sound-master/scripts/sound.ps1"
& $sound separate './music.wav' --out './music_stems_v01'
```

The script decodes the first audio stream to stereo. It chooses CUDA or CPU automatically. If GPU memory is limited, add `--device cpu`. Existing output folders are refused.

## Check the result

Hybrid Demucs processes 44.1 kHz audio in six-second blocks with a one-second crossfade between blocks. The output contains four aligned 48 kHz, 24-bit stereo WAVs named `drums.wav`, `bass.wav`, `other.wav` and `vocals.wav`. If a stem or their sum would exceed −1 dBFS sample peak, the script applies one common attenuation. See `common_gain_db` in `separation.json`. Measure delivery true peak separately.

Line up all four stems at the same start and mute the original. Compare their sum with the original at matched loudness, then solo the part you intend to change. Check sibilants, cymbals, long reverb and drum attacks for bleed, metallic flutter or broken tails. If artifacts distract, use the estimated stems only where a change is needed and keep the original mix elsewhere.
