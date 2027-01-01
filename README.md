# 声音大师 · 沈律

面向影视剪辑的中文 Codex 技能。可以先审听画面和同期声，确定配乐与拟音的落点，再用本地脚本制作可编辑的分轨包。适用于运动、汽车、产品广告和预告片。

> 沈律，帮我把这条 25 帧的广告做成声音小样。保留演员的呼吸，第 50 帧听见卡扣，环境声在这一瞬间让开。给我单条声音、从片头对齐的分轨和试听总混，先别改工程。

## 安装

将仓库根目录作为 `sound-master` 技能目录，确保 `SKILL.md` 直接位于该目录下。下面的 PowerShell 示例适用于有仓库读取权限、已安装 Git 和 Python 的 Windows 环境。已有同名技能请先保留旧版，避免覆盖本机配置。

```powershell
$skill = "$HOME/.codex/skills/sound-master"
git clone https://github.com/luyaolum-code/sound-master.git $skill
Set-Location -LiteralPath $skill
python -m venv .venv
$env:SHENLV_PYTHON = "$skill/.venv/Scripts/python.exe"
& $env:SHENLV_PYTHON -m pip install -r requirements.txt
& ./scripts/sound.ps1 doctor
```

需要 Python 3.10 或更新版本、NumPy 和 FFmpeg。将 FFmpeg 加入 PATH 或用 `SHENLV_FFMPEG` 指定可执行文件。示例环境变量仅作用于当前进程，后续可激活该虚拟环境或在运行前设置解释器路径。真峰值与响度需要 loudnorm 滤镜，保调变速需要 rubberband。使用 `doctor` 查看滤镜检测结果。

在 Codex 中用 `$sound-master` 或「沈律」调用。单独阅读[声音设计](references/design.md)、[配乐重剪](references/scoring.md)和[混音复听](references/mixing.md)不依赖本地音频工具。

## 常用操作

```powershell
& ./scripts/sound.ps1 inspect ./音乐.wav --fps 25 --out ./节拍.json
& ./scripts/sound.ps1 render ./剪辑单.json ./声音_01
& ./scripts/sound.ps1 resolve ./声音_01/manifest.json --mode clips
& $env:SHENLV_PYTHON -m unittest discover -s tests
```

[剪辑单示例与完整参数](references/tools.md)涵盖变速、均衡、淡化与音量包络。输出为 48 kHz、24 位立体声 WAV。将独立片段按清单定位，或把整轨从同一起点播放。总混用于核对，勿同时叠放。输出目录必须是新目录。节拍估算适用于稳定速度的音乐，关键动作请按实际起音复核。

## 可选组件

- **Sound** 用于生成原创器乐、环境声和音效。需要宿主提供 `audiogen:generate-audio`。可独立使用已有的本地音频。协作剪辑技能 `edit-master` 另行安装。
- **四轨分离** 需要兼容的 PyTorch 和 torchaudio。可用 `SHENLV_SEPARATE_PYTHON` 指向独立解释器。将 [PyTorch 提供的 Hybrid Demucs 权重](https://download.pytorch.org/torchaudio/models/hdemucs_high_trained.pt) 放到 `~/.cache/sound-master/models/hdemucs_high_trained.pt`。运行目录可改用 `SHENLV_RUNTIME`，脚本会校验模型。详见[分离说明](references/separate.md)。
- **DaVinci Resolve** 的本地脚本连接适用于 Windows。参见[预检与落轨](references/resolve.md)。默认只做离线预检。执行写入会创建时间线副本并使用共享媒体池，不会自动保存。仓库的接口测试使用模拟工程，实际操作仍需核对副本和落点。

仓库只包含技能、文档、脚本和离线测试。媒体文件、模型、第三方运行环境与用户工程均需另行准备。外发渲染包前检查 recipe.json 中的绝对素材路径。
