# 分离已有音乐

[English](en/separate.md) · [返回首页](../README.zh-CN.md)

用户提供了成品音乐，希望弱化人声、单独调整鼓和低音或用分轨剪过桥时使用。若原有独立轨可用，优先沿用。先核对源文件，镜头同期、配音、音效一同混入的版本可能把环境声误归到人声或伴奏。

在 PowerShell 中将示例路径换成实际输入和新的输出目录。

```powershell
$s = "$HOME/.agents/skills/sound-master"
& "$s/scripts/sound.ps1" separate "./用户配乐.wav" --out "./配乐分轨_v01"
```

读取首个音频流，按立体声解码。默认自动选择 CUDA 或 CPU。若显存吃紧，追加 `--device cpu`。不覆盖已有目录。输出目录所在卷每分钟音频预留约 170 MB 工作空间。分离需要支持 `torchaudio.models.hdemucs_high` 的 PyTorch 和 torchaudio，测试组合为 2.7.0。请另行下载 [Hybrid Demucs 模型](https://download.pytorch.org/torchaudio/models/hdemucs_high_trained.pt) 并放到下文指定的位置。可用 `SHENLV_SEPARATE_PYTHON` 指定兼容解释器。使用 `SHENLV_RUNTIME` 下的 `models/hdemucs_high_trained.pt` 离线推理，默认运行目录为 `~/.cache/sound-master`，模型校验失败应先查明原因。

Hybrid Demucs 在 44.1 kHz 下按 6 秒分块推理，相邻块重叠 1 秒，交叉淡化后输出对齐的 48 kHz、24 位立体声 WAV。四轨文件为 `drums.wav`、`bass.wav`、`other.wav` 和 `vocals.wav`。若单轨或四轨相加的采样峰值过高，所有轨道统一衰减到不超过 −1 dBFS，实际增益见 `separation.json`。交付真峰值另测。

四轨同一位置起放，先静音原曲，检查混合后与原版的听感差异，再独听需要调整的轨道。重点复听齿音、镲片、长混响和鼓的起音，留意串音、金属颤动与尾音破碎。必要时只在目标段落局部衰减，干净处保留原曲。分离结果属于模型估算，不能承诺完美还原录音室分轨。
