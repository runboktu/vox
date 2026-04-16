<h1 align="center">🎙️ vox</h1>

<p align="center">
<strong>文字转语音命令行工具 — 多引擎、zero-shot 音色克隆、多语言</strong>
</p>

<p align="center">
<a href="https://pypi.org/project/vox/"><img src="https://img.shields.io/pypi/v/vox?color=blue" alt="PyPI"></a>
<img src="https://img.shields.io/pypi/pyversions/vox" alt="Python">
<img src="https://img.shields.io/pypi/l/vox" alt="License">
</p>

---

基于 [CosyVoice 3.0](https://github.com/FunAudioLLM/CosyVoice)（阿里达摩院）实现高保真语音合成与 zero-shot 音色克隆，以 [edge-tts](https://github.com/rany2/edge-tts)（微软 Edge 在线 TTS）作为轻量 fallback 引擎。

## 特性

- **Zero-shot 音色克隆** — 提供 3-30s 参考音频即可克隆
- **多引擎支持** — CosyVoice（离线，支持克隆） / edge-tts（在线，零部署）
- **多语言** — 中文、英文、日文等 300+ 音色
- **多格式输出** — WAV / MP3 / FLAC / OGG
- **长文本分段** — 自动按标点断句，分段合成后拼接
- **流式合成** — CosyVoice 支持实时流式推理

## 安装

```bash
# 基础安装（仅 edge-tts，无需 GPU）
pip install vox

# 安装 CosyVoice 支持（需要 PyTorch + NVIDIA GPU）
pip install "vox[cosyvoice]"
```

## 快速开始

```bash
# 最简单的用法（默认使用 edge 引擎）
vox speak "你好，世界"

# 指定音色
vox speak "大家好" --voice zh-CN-YunxiNeural -o demo.wav

# 指定输出格式
vox speak "你好" -o hello.mp3 -f mp3

# 英文
vox speak "Hello world" --voice en-US-JennyNeural -o en.wav
```

## 音色克隆（CosyVoice）

```bash
# 1. 下载模型（仅首次）
vox download cosyvoice

# 2. 创建克隆音色
vox clone --name my-voice --ref-audio ./my-voice.wav --ref-text "这是参考音频的内容"

# 3. 用克隆音色合成
vox speak "用我的声音说话" --voice my-voice --engine cosyvoice -o output.wav

# 或临时克隆（不保存）
vox speak "临时克隆" \
  --ref-audio ./sample.wav \
  --ref-text "参考文本" \
  --engine cosyvoice \
  -o output.wav
```

## 使用

### `vox speak` — 文字转语音

```bash
# 显式指定引擎
vox speak "测试" --engine edge -o edge.wav          # 快速，在线
vox speak "测试" --engine cosyvoice -o cosy.wav     # 离线，支持克隆

# 从文件读取长文本
vox speak --file article.txt --voice zh-CN-XiaoxiaoNeural -o article.mp3

# 调整语速
vox speak "说得快一点" --speed 1.5 -o fast.wav

# 流式输出
vox speak "实时流式播放" --stream --voice zh-CN-XiaoxiaoNeural
```

### `vox clone` — 音色克隆

```bash
# 创建克隆音色（同时提供参考文本，质量更高）
vox clone --name my-voice \
  --ref-audio ./my-sample.wav \
  --ref-text "这是我的声音样本"

# 列出已保存的克隆音色
vox clone --list

# 删除克隆音色
vox clone --delete my-voice
```

### `vox list` — 查看可用音色

```bash
# 列出所有音色（预置 + 克隆）
vox list

# 按引擎筛选
vox list --engine edge
vox list --engine cosyvoice

# 仅显示克隆音色
vox list --cloned
```

### `vox config` — 配置管理

```bash
# 查看当前配置
vox config show

# 设置默认引擎
vox config set engine edge

# 设置默认音色
vox config set default_voice zh-CN-XiaoxiaoNeural

# 设置输出格式
vox config set output_format mp3
```

## edge-tts 中文音色

| 音色 | 性别 | 特点 |
|------|------|------|
| `zh-CN-XiaoxiaoNeural` | 女 | 标准，最常用 |
| `zh-CN-XiaoyiNeural` | 女 | 温柔 |
| `zh-CN-YunxiNeural` | 男 | 自然，推荐 |
| `zh-CN-YunjianNeural` | 男 | 低沉有力 |
| `zh-CN-YunxiaNeural` | 男 | 年轻 |
| `zh-CN-YunyangNeural` | 男 | 新闻播报风格 |
| `zh-CN-liaoning-XiaobeiNeural` | 女 | 东北话 |
| `zh-CN-shaanxi-XiaoniNeural` | 女 | 陕西话 |

完整 300+ 音色列表见 `vox list`。

## 配置

配置文件位于 `~/.vox/config.yaml`，优先级从高到低：

```
CLI 参数 > 环境变量 (VOX_ENGINE, VOX_VOICE) > 配置文件 > 默认值
```

## 项目结构

```
vox/
├── pyproject.toml              # 项目元数据、依赖、CLI 入口
├── src/tts_cli/
│   ├── cli.py                  # Typer CLI 入口
│   ├── config.py               # 配置管理
│   ├── engines/
│   │   ├── base.py             # 抽象引擎接口 TTSEngine
│   │   ├── cosyvoice.py        # CosyVoice 引擎适配
│   │   ├── edge.py             # edge-tts 引擎适配
│   │   └── registry.py         # 引擎注册表
│   ├── models/
│   │   ├── voice.py            # VoiceProfile / VoiceInfo
│   │   └── audio.py            # AudioFormat 枚举
│   ├── services/
│   │   ├── synthesizer.py      # 合成服务（文本分段+后处理）
│   │   ├── cloner.py           # 克隆服务（校验+管理）
│   │   └── audio_io.py         # 音频格式转换、校验
│   └── utils/
│       ├── download.py         # 模型下载（ModelScope/HuggingFace）
│       ├── text.py             # 文本分段、清洗
│       └── logging.py          # Rich 日志
├── voices/                     # 克隆音色存储目录
├── models/                     # 模型权重目录
└── tests/
```

## 许可证

MIT
