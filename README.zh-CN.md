![声音大师 · 沈律｜Sound Master](assets/cover.jpg)

<p align="center">
  <a href="README.md">English</a> &nbsp;·&nbsp; <strong>简体中文</strong> &nbsp; / &nbsp;
  <a href="#快速安装">快速安装</a> &nbsp;·&nbsp; <a href="#听听第-50-帧">试听对比</a> &nbsp;·&nbsp;
  <a href="https://github.com/luyaolum-code/sound-master/releases">下载版本</a> &nbsp;·&nbsp; <a href="LICENSE">MIT</a>
</p>

# 声音大师 · 沈律

**跟着画面设计配乐，把拟音对准动作，再把可以单独调整的声音交给达芬奇。** 这是一个支持中英文的 Codex 技能，提供影视声音设计指南，以及节拍分析、响度测量和分轨渲染工具。

> **在 Codex 里试试**<br>
> $sound-master 沈律，滑雪这段保留人物呼吸。让观众先听清板刃切雪，再让鼓点回来。给我声音落点、试听总混和独立音轨，先别改时间线。

## 听听第 50 帧

五秒的小样里，卡扣在第 2 秒合上。保持卡扣本身的音量，怎样让这一声听得更清楚？

| | A 版 · 环境声保持原样 | B 版 · 环境声短暂降低 |
| --- | --- | --- |
| 卡扣起音，25 帧/秒 | 第 50 帧 · 2.000 秒 | 第 50 帧 · 2.000 秒 |
| 卡扣声音 | 完全相同 | 完全相同 |
| 扣合瞬间的环境声 | 不变 | 降低 4.5 dB |
| 试听文件 | `baseline/mix.wav` | `ducked/mix.wav` |

从[版本发布页下载 A/B 小样](https://github.com/luyaolum-code/sound-master/releases/latest)，或按下方步骤运行[示例脚本](examples/demo.py)。两版使用同一组人工合成的测试信号。试听时留意卡扣前后环境声的起伏。脚本会检查卡扣开始发声的采样位置、两版卡扣轨是否相同，以及环境声实际降低了多少。

## 快速安装

首次安装需要 Windows、PowerShell、Git 和支持 `venv` 的 Python 3.10 或更高版本。安装脚本会在技能目录里创建独立的 `.venv`，安装 NumPy 和随 `imageio-ffmpeg` 提供的 FFmpeg，然后检查音频工具。安装完成后，示例可以离线运行，无需自备录音、下载分离模型或启动达芬奇。

```powershell
$skill = "$HOME/.agents/skills/sound-master"
git clone https://github.com/luyaolum-code/sound-master.git $skill
Set-Location -LiteralPath $skill
./setup.ps1
./scripts/sound.ps1 demo "$HOME/sound-demo"
```

打开 `$HOME/sound-demo` 对比两版 WAV，并查看测量结果 `verification.json`。每次运行请使用新的输出目录。需要指定解释器时运行 `./setup.ps1 -Python '<python.exe 的完整路径>'`。已有同名技能时先保留本地修改，避免重复安装。

在 Codex 中输入 `$sound-master` 或直接叫「沈律」。如果没有显示，重启 Codex 并核对[技能目录](https://developers.openai.com/codex/skills/)。只阅读[制作指南](#制作指南)无需安装 Python 工具。

## 使用自己的素材

以下命令从技能根目录运行。请换成自己的音乐路径和[声音剪辑单](references/tools.md)。最后一行只离线检查交付包。

```powershell
./scripts/sound.ps1 inspect ./score.wav --fps 25 --out ./beats.json
./scripts/sound.ps1 render ./cues.json ./mix-01
./scripts/sound.ps1 resolve ./mix-01/manifest.json --mode clips
```

| 输出 | 在剪辑里怎么用 |
| --- | --- |
| `mix.wav` | 试听剪辑单中的全部声音，48 kHz、24 位立体声。 |
| `clips/` | 按标注帧位逐条挪动音效。同组重叠的片段会分配到不同轨道。 |
| `stems/` | 所有整轨从同一起点播放。整轨和单条片段选一套，避免叠音。 |
| `cues.csv` · `manifest.json` | 核对素材入点、时间线位置和混音测量值。 |
| `recipe.json` | 调整参数后重新渲染。外发前检查里面的绝对素材路径。 |

## 制作指南

| 剪辑中遇到的问题 | 对应指南 |
| --- | --- |
| 音乐应该从哪一秒进、什么时候收？ | [配乐创作与音乐重剪](references/scoring.md) |
| 怎样让落地既有分量，又听得出材质？ | [拟音、空间与转场](references/design.md) |
| 人声怎样压得住音乐，同时保留节奏？ | [混音与复听](references/mixing.md) |
| 实际起音与最近的画面帧相差几毫秒？ | [节拍分析与声音剪辑单](references/tools.md) |
| 能否只降低鼓点，保留贝斯？ | [音乐四轨分离](references/separate.md) |
| 如何把分轨放进达芬奇并保留原版？ | [达芬奇预检与落轨](references/resolve.md) |

## 按需接入

- **Sound** 负责生成原创器乐、环境声和音效，需要当前环境提供 `audiogen:generate-audio`。已有录音可以直接交给本地脚本处理。
- **Hybrid Demucs** 需要匹配的 PyTorch、torchaudio 和[模型权重](https://download.pytorch.org/torchaudio/models/hdemucs_high_trained.pt)。分离后请复听串音和瞬态损失。
- **DaVinci Resolve** 实际落轨需要 Windows 上的本地脚本接口。只有同时使用 `--live` 和 `--apply` 才会写入时间线副本。副本与原版共享媒体池，WAV 内已有的处理不能在 Fairlight 中逐项撤销，落轨后需要带画面复听。

## 验证与许可

运行 `./.venv/Scripts/python.exe -m unittest discover -s tests` 检查节拍检测与模拟达芬奇工程。运行 `./scripts/sound.ps1 doctor` 查看 FFmpeg 和滤镜。交付前请在实际工程里核对声音落点。

[MIT 许可证](LICENSE) · © 2027 luyaolum-code。第三方工具和模型权重按各自的许可证使用。
