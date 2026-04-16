# 🎙️ TTS CLI 技术方案 — 文字转语音（含音色克隆）

## 一、需求分析

| 维度 | 要求 |
|------|------|
| 核心功能 | 文字转语音 + 从参考音频克隆音色 |
| 交互方式 | 命令行工具 (CLI) |
| 语言 | 中文为主，支持多语言（英文、日文等） |
| 克隆方式 | Zero-shot：提供 5-30s 参考音频即可克隆 |
| 输出格式 | WAV / MP3 / FLAC |
| 部署 | 本地部署（消费级 GPU / CPU fallback） |

## 二、技术选型

### 2.1 TTS 引擎对比

| 引擎 | 中文 | 克隆方式 | 音质 | 延迟 | 参数量 | License | 维护状态 |
|------|:----:|----------|------|------|--------|---------|----------|
| **CosyVoice 3.0** | ✅✅ | Zero-shot (3-10s) | ⭐⭐⭐⭐⭐ | 150ms (streaming) | 0.5B | Apache 2.0 | 🟢 活跃 (阿里) |
| Fish Speech S2 | ✅✅ | Zero-shot (需+文本) | ⭐⭐⭐⭐⭐ | ~200ms | 4B | Research Only | 🟢 活跃 |
| GPT-SoVITS v3 | ✅✅ | Zero-shot + Few-shot | ⭐⭐⭐⭐ | 较慢 | 407M | MIT | 🟢 活跃 |
| ChatTTS | ✅ | 无克隆 | ⭐⭐⭐⭐ | 快 | ~700M | Apache 2.0 | 🟡 减缓 |
| XTTS v2 | ✅ | Zero-shot (6s) | ⭐⭐⭐ | 中 | 1.8B | AGPL | 🔴 停更 |
| Bark | ✅ | 无正式克隆 | ⭐⭐⭐ | 慢 | ~1B | MIT | 🔴 停更 |
| edge-tts | ✅ | 无（微软预置音色） | ⭐⭐⭐⭐ | 极快 | API | 免费 | 🟢 |

### 2.2 推荐：CosyVoice 3.0 作为核心引擎

**选择理由：**

1. **Zero-shot 克隆质量顶尖** — 3-10s 参考音频即可高保真克隆，跨语言可用
2. **中文效果最佳** — 阿里达摩院出品，中文 CER 1.45%，说话人相似度 75.7%
3. **轻量高效** — 仅 0.5B 参数，消费级 GPU（6GB VRAM）即可运行，CPU 也可推理
4. **流式推理** — KV cache + SDPA 优化，150ms 延迟，支持实时场景
5. **Apache 2.0 开源** — 商用无顾虑
6. **活跃维护** — CosyVoice 1.0 → 2.0 → 3.0 持续迭代

**备选引擎策略：**

- **edge-tts**（微软 Edge 在线 TTS）作为无克隆需求的轻量 fallback — 零部署成本、极低延迟
- **GPT-SoVITS** 作为可选插件引擎 — 需要更高保真克隆时可 fine-tune

### 2.3 CLI 框架选型

| 选择 | 理由 |
|------|------|
| **Typer** | 现代 Python CLI 框架，基于 type hints，代码简洁；底层是 Click，生态成熟 |
| **Rich** | 终端富文本输出（进度条、表格、语法高亮） |
| **Pydantic** | 配置文件校验与序列化 |
| **Pydantic Settings** | 多层配置管理（默认值 → 配置文件 → 环境变量 → CLI 参数） |

### 2.4 完整依赖清单

```
# CLI 核心
typer>=0.12.0
rich>=13.0.0
pydantic>=2.0
pydantic-settings>=2.0

# TTS 引擎
cosyvoice              # CosyVoice（从 GitHub 安装）
edge-tts>=6.1.0        # Edge TTS fallback
torch>=2.0.0           # PyTorch
torchaudio>=2.0.0      # 音频 I/O
modelscope>=1.10.0     # 模型下载

# 音频处理
pydub>=0.25.1          # 音频格式转换
soundfile>=0.12.0      # WAV/FLAC 读写

# 工具
httpx>=0.27.0          # HTTP 客户端（edge-tts）
platformdirs>=4.0.0    # 跨平台路径管理
```

## 三、系统架构

```
┌─────────────────────────────────────────────────────────┐
│                      CLI Entry Point                     │
│                    (typer + rich)                        │
├──────────┬──────────┬──────────┬────────────────────────┤
│  speak   │  clone   │  list    │  config / download    │
│  (合成)  │  (克隆)  │  (列表)  │  (配置/下载)          │
├──────────┴──────────┴──────────┴────────────────────────┤
│                    Core Engine Layer                     │
│  ┌─────────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │ CosyVoice   │  │ EdgeTTS      │  │ GPT-SoVITS    │  │
│  │ Engine      │  │ Engine       │  │ Engine(opt)   │  │
│  │ (primary)   │  │ (fallback)   │  │               │  │
│  └──────┬──────┘  └──────┬───────┘  └───────┬───────┘  │
│         │                │                  │           │
├─────────┴────────────────┴──────────────────┴───────────┤
│                  Abstract Engine Interface                │
│  ┌─────────────────────────────────────────────────────┐│
│  │ class TTSEngine(ABC):                               ││
│  │   synthesize(text, output, voice, ...) -> Path      ││
│  │   clone_voice(ref_audio, ref_text?) -> VoiceProfile ││
│  │   list_voices() -> List[VoiceInfo]                  ││
│  └─────────────────────────────────────────────────────┘│
├─────────────────────────────────────────────────────────┤
│                 Infrastructure Layer                     │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────┐ │
│  │ Audio    │  │ Model    │  │ Config   │  │ Cache  │ │
│  │ Processor│  │ Manager  │  │ Manager  │  │ Manager│ │
│  └──────────┘  └──────────┘  └──────────┘  └────────┘ │
└─────────────────────────────────────────────────────────┘
```

## 四、项目结构

```
audio/
├── pyproject.toml              # 项目元数据、依赖、CLI 入口
├── README.md
├── src/
│   └── tts_cli/
│       ├── __init__.py
│       ├── cli.py              # Typer CLI 入口（所有命令定义）
│       ├── config.py           # 配置管理（Pydantic Settings）
│       ├── engines/
│       │   ├── __init__.py
│       │   ├── base.py         # 抽象引擎接口 TTSEngine
│       │   ├── cosyvoice.py    # CosyVoice 引擎适配
│       │   ├── edge.py         # edge-tts 引擎适配
│       │   └── registry.py     # 引擎注册表
│       ├── models/
│       │   ├── __init__.py
│       │   ├── voice.py        # VoiceProfile / VoiceInfo 数据模型
│       │   └── audio.py        # AudioFormat 等音频相关模型
│       ├── services/
│       │   ├── __init__.py
│       │   ├── synthesizer.py  # 合成服务（编排引擎+后处理）
│       │   ├── cloner.py       # 克隆服务（管理参考音频+特征提取）
│       │   └── audio_io.py     # 音频读写、格式转换（pydub）
│       └── utils/
│           ├── __init__.py
│           ├── download.py     # 模型下载工具（modelscope）
│           ├── text.py         # 文本预处理（分段、SSML）
│           └── logging.py      # Rich 日志配置
├── voices/                     # 默认语音库存储目录
│   └── .gitkeep
├── models/                     # 默认模型权重目录（.gitignore）
└── tests/
    ├── __init__.py
    ├── test_cli.py
    ├── test_engines/
    │   ├── test_cosyvoice.py
    │   └── test_edge.py
    └── test_services/
        └── test_synthesizer.py
```

## 五、CLI 命令设计

### 5.1 命令总览

```
tts [OPTIONS] COMMAND [ARGS]...

Commands:
  speak     文字转语音（核心命令）
  clone     从参考音频创建克隆音色
  list      列出可用音色
  config    查看/修改配置
  download  下载模型权重
```

### 5.2 核心命令详细设计

#### `tts speak` — 文字转语音

```bash
# 基础用法：内置音色
tts speak "你好，世界" --voice zh-CN-XiaoxiaoNeural --output hello.wav

# 从文件读取长文本
tts speak --file article.txt --voice zh-CN-XiaoxiaoNeural --output article.mp3

# 使用克隆音色
tts speak "用克隆的声音说话" --voice my-cloned-voice --engine cosyvoice --output out.wav

# 直接指定参考音频（临时克隆，不保存）
tts speak "临时克隆" --ref-audio ./sample.wav --ref-text "这是参考文本" --output out.wav

# 流式输出（实时播放）
tts speak "实时流式播放" --stream --voice my-voice

# 指定引擎
tts speak "测试" --engine edge          # 使用 edge-tts（快速、无需GPU）
tts speak "测试" --engine cosyvoice      # 使用 CosyVoice（支持克隆）
```

**参数表：**

| 参数 | 类型 | 必填 | 说明 |
|------|------|:----:|------|
| `text` | str | ⚠️ 与 --file 二选一 | 要合成的文本 |
| `--file` | Path | ⚠️ 二选一 | 从文件读取文本 |
| `--voice` / `-v` | str | 否 | 音色名称或 voice_id |
| `--ref-audio` | Path | 否 | 参考音频（临时 zero-shot 克隆） |
| `--ref-text` | str | 否 | 参考音频对应文本（部分引擎需要） |
| `--engine` / `-e` | str | 否 | 引擎：cosyvoice / edge（默认 cosyvoice） |
| `--output` / `-o` | Path | 否 | 输出文件路径（默认 output.wav） |
| `--format` / `-f` | str | 否 | 输出格式：wav / mp3 / flac（默认 wav） |
| `--stream` | bool | 否 | 流式输出到扬声器 |
| `--speed` | float | 否 | 语速倍率（0.5-2.0，默认 1.0） |
| `--language` / `-l` | str | 否 | 语言代码（zh/en/ja 等，默认自动检测） |

#### `tts clone` — 创建克隆音色

```bash
# 基础克隆：提供参考音频
tts clone --name my-voice --ref-audio ./my-voice-sample.wav

# 提供参考音频+文本（提升质量）
tts clone --name my-voice --ref-audio ./sample.wav --ref-text "这是参考音频里说的话"

# 查看已保存的克隆音色
tts clone --list

# 删除克隆音色
tts clone --delete my-voice
```

**参数表：**

| 参数 | 类型 | 必填 | 说明 |
|------|------|:----:|------|
| `--name` / `-n` | str | ⚠️ 与 --list/--delete 互斥 | 音色名称（保存后的标识） |
| `--ref-audio` | Path | 是（与 --name 配合） | 参考音频文件（3-30s，WAV/MP3） |
| `--ref-text` | str | 否 | 参考音频对应文本 |
| `--list` | bool | 否 | 列出已保存的克隆音色 |
| `--delete` | str | 否 | 删除指定克隆音色 |

#### `tts list` — 列出可用音色

```bash
# 列出所有可用音色
tts list

# 按引擎筛选
tts list --engine edge
tts list --engine cosyvoice

# 仅列出克隆音色
tts list --cloned
```

#### `tts config` — 配置管理

```bash
# 查看当前配置
tts config show

# 设置默认引擎
tts config set engine cosyvoice

# 设置默认音色
tts config set default_voice zh-CN-XiaoxiaoNeural

# 设置模型存储路径
tts config set model_dir ~/.tts-models

# 设置 CosyVoice 推理设备
tts config set device cuda  # 或 cpu
```

#### `tts download` — 下载模型权重

```bash
# 下载 CosyVoice 3.0 模型（默认）
tts download cosyvoice

# 下载指定版本
tts download cosyvoice --version 2.0

# 指定存储路径
tts download cosyvoice --dir ./my-models
```

## 六、配置文件设计

### 6.1 配置文件位置

```
~/.tts-cli/config.yaml          # 主配置文件
~/.tts-cli/voices/              # 克隆音色存储
~/.tts-cli/models/              # 模型权重存储
```

使用 `platformdirs` 管理跨平台路径：

| 平台 | 路径 |
|------|------|
| macOS | `~/Library/Application Support/tts-cli/` |
| Linux | `~/.local/share/tts-cli/` 或 `~/.config/tts-cli/` |
| Windows | `%APPDATA%/tts-cli/` |

为简化使用，统一使用 `~/.tts-cli/` 作为配置根目录。

### 6.2 配置文件结构

```yaml
# ~/.tts-cli/config.yaml

# 默认引擎
engine: cosyvoice

# 默认音色（null 表示使用引擎默认）
default_voice: null

# 输出格式
output_format: wav

# 引擎配置
engines:
  cosyvoice:
    model_dir: ~/.tts-cli/models/cosyvoice
    model_version: "3.0"            # 1.0 / 2.0 / 3.0
    device: auto                     # auto / cuda / cpu / mps
    streaming: false
  edge:
    # edge-tts 无需额外配置，在线 API
    rate: "+0%"                      # 语速调整
    volume: "+0%"                    # 音量调整

# 克隆音色存储
voices_dir: ~/.tts-cli/voices

# 音频后处理
postprocess:
  sample_rate: 24000
  normalize: true
  target_db: -3.0                    # 归一化目标分贝
```

### 6.3 配置优先级（高 → 低）

```
CLI 参数 > 环境变量 (TTS_ENGINE, TTS_VOICE) > 配置文件 > 默认值
```

## 七、核心模块设计

### 7.1 引擎抽象层 (`engines/base.py`)

```python
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Generator

from tts_cli.models.voice import VoiceProfile, VoiceInfo


class TTSEngine(ABC):
    """所有 TTS 引擎的抽象基类"""

    @property
    @abstractmethod
    def name(self) -> str:
        """引擎标识，如 'cosyvoice', 'edge'"""
        ...

    @property
    @abstractmethod
    def supports_cloning(self) -> bool:
        """是否支持音色克隆"""
        ...

    @property
    @abstractmethod
    def supports_streaming(self) -> bool:
        """是否支持流式输出"""
        ...

    @abstractmethod
    def synthesize(
        self,
        text: str,
        output: Path,
        voice: Optional[str] = None,
        ref_audio: Optional[Path] = None,
        ref_text: Optional[str] = None,
        speed: float = 1.0,
        language: Optional[str] = None,
        stream: bool = False,
    ) -> Path:
        """
        执行 TTS 合成。

        Args:
            text: 要合成的文本
            output: 输出文件路径
            voice: 音色名称（预置或已保存的克隆音色）
            ref_audio: 参考音频路径（临时 zero-shot 克隆）
            ref_text: 参考音频对应文本
            speed: 语速倍率 (0.5-2.0)
            language: 语言代码
            stream: 是否流式输出

        Returns:
            输出文件的 Path
        """
        ...

    def synthesize_stream(
        self,
        text: str,
        voice: Optional[str] = None,
        ref_audio: Optional[Path] = None,
        ref_text: Optional[str] = None,
        speed: float = 1.0,
        language: Optional[str] = None,
    ) -> Generator[bytes, None, None]:
        """
        流式合成，逐块返回音频数据。

        默认实现调用 synthesize 并读取整个文件后返回。
        支持流式的引擎应覆写此方法以实现真正的流式。
        """
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            output = Path(f.name)

        self.synthesize(text, output, voice, ref_audio, ref_text, speed, language)
        yield output.read_bytes()

    @abstractmethod
    def clone_voice(
        self,
        name: str,
        ref_audio: Path,
        ref_text: Optional[str] = None,
    ) -> VoiceProfile:
        """
        从参考音频创建克隆音色。

        Args:
            name: 音色名称
            ref_audio: 参考音频文件路径
            ref_text: 参考音频对应文本（可选，部分引擎需要）

        Returns:
            保存后的 VoiceProfile
        """
        ...

    @abstractmethod
    def list_voices(self) -> list[VoiceInfo]:
        """列出可用音色"""
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """检查引擎是否可用（模型是否下载、依赖是否安装）"""
        ...

    def warmup(self) -> None:
        """
        预热引擎（加载模型到内存）。

        默认不做任何事。重型引擎（如 CosyVoice）应覆写此方法。
        """
        pass
```

### 7.2 CosyVoice 引擎适配 (`engines/cosyvoice.py`)

```python
import logging
from pathlib import Path
from typing import Optional, Generator

from tts_cli.engines.base import TTSEngine
from tts_cli.models.voice import VoiceProfile, VoiceInfo

logger = logging.getLogger(__name__)


class CosyVoiceEngine(TTSEngine):
    """
    CosyVoice 3.0 引擎适配器。

    关键依赖：
    - cosyvoice (从 https://github.com/FunAudioLLM/CosyVoice 安装)
    - torch, torchaudio
    - modelscope (模型下载)

    模型版本映射：
    - 3.0 → FunAudioLLM/Fun-CosyVoice3-0.5B-2512
    - 2.0 → FunAudioLLM/CosyVoice2-0.5B
    - 1.0 → FunAudioLLM/CosyVoice-300M
    """

    name = "cosyvoice"
    supports_cloning = True
    supports_streaming = True

    MODEL_IDS = {
        "3.0": "FunAudioLLM/Fun-CosyVoice3-0.5B-2512",
        "2.0": "FunAudioLLM/CosyVoice2-0.5B",
        "1.0": "FunAudioLLM/CosyVoice-300M",
    }

    def __init__(self, config: dict):
        self.config = config
        self._model = None  # 懒加载

    @property
    def model(self):
        """懒加载 CosyVoice 模型"""
        if self._model is None:
            model_dir = Path(self.config["model_dir"]).expanduser()
            if not model_dir.exists():
                raise FileNotFoundError(
                    f"CosyVoice 模型未下载。请运行: tts download cosyvoice"
                )

            version = self.config.get("model_version", "3.0")

            if version in ("3.0", "2.0"):
                from cosyvoice.cli.cosyvoice import CosyVoice2
                self._model = CosyVoice2(str(model_dir))
            else:
                from cosyvoice.cli.cosyvoice import CosyVoice
                self._model = CosyVoice(str(model_dir))

            logger.info(f"CosyVoice {version} 模型加载完成: {model_dir}")

        return self._model

    def _resolve_device(self) -> str:
        """自动选择推理设备"""
        device = self.config.get("device", "auto")
        if device != "auto":
            return device

        import torch
        if torch.cuda.is_available():
            return "cuda"
        elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps"
        return "cpu"

    def synthesize(
        self,
        text: str,
        output: Path,
        voice: Optional[str] = None,
        ref_audio: Optional[Path] = None,
        ref_text: Optional[str] = None,
        speed: float = 1.0,
        language: Optional[str] = None,
        stream: bool = False,
    ) -> Path:
        import torchaudio

        model = self.model

        if ref_audio:
            # 临时 zero-shot 克隆
            return self._synthesize_zero_shot(
                model, text, ref_audio, ref_text, output, stream
            )
        elif voice:
            # 使用已保存的克隆音色
            profile = self._load_voice_profile(voice)
            return self._synthesize_zero_shot(
                model, text, profile.ref_audio_path, profile.ref_text, output, stream
            )
        else:
            # 引擎默认音色（sft 推理）
            return self._synthesize_default(model, text, output, stream)

    def _synthesize_zero_shot(
        self, model, text: str, ref_audio: Path, ref_text: Optional[str],
        output: Path, stream: bool
    ) -> Path:
        """Zero-shot 克隆推理"""
        import torchaudio

        prompt_speech, sr = torchaudio.load(str(ref_audio))
        prompt_text = ref_text or ""

        if stream:
            for i, chunk in enumerate(model.stream_sft_zero_shot(
                tts_text=text,
                prompt_text=prompt_text,
                prompt_speech=prompt_speech,
            )):
                chunk_path = output.parent / f"{output.stem}_{i}.wav"
                torchaudio.save(str(chunk_path), chunk, sr)
        else:
            for i, speech in enumerate(model.sft_zero_shot(
                tts_text=text,
                prompt_text=prompt_text,
                prompt_speech=prompt_speech,
            )):
                torchaudio.save(str(output), speech, sr)

        return output

    def _synthesize_default(self, model, text: str, output: Path,
                            stream: bool) -> Path:
        """使用引擎预置音色推理"""
        import torchaudio

        # 使用第一个可用 speakers
        if stream:
            for i, chunk in enumerate(model.stream_sft(
                tts_text=text, spk_id=0
            )):
                chunk_path = output.parent / f"{output.stem}_{i}.wav"
                torchaudio.save(str(chunk_path), chunk, 22050)
        else:
            for speech in model.sft(tts_text=text, spk_id=0):
                torchaudio.save(str(output), speech, 22050)

        return output

    def synthesize_stream(
        self,
        text: str,
        voice: Optional[str] = None,
        ref_audio: Optional[Path] = None,
        ref_text: Optional[str] = None,
        speed: float = 1.0,
        language: Optional[str] = None,
    ) -> Generator[bytes, None, None]:
        """真正的流式合成，逐块 yield 音频 bytes"""
        import torchaudio
        import io

        model = self.model

        if ref_audio or voice:
            if voice:
                profile = self._load_voice_profile(voice)
                ref_audio_path = profile.ref_audio_path
                prompt_text = profile.ref_text or ""
            else:
                ref_audio_path = ref_audio
                prompt_text = ref_text or ""

            prompt_speech, sr = torchaudio.load(str(ref_audio_path))

            for chunk in model.stream_sft_zero_shot(
                tts_text=text,
                prompt_text=prompt_text,
                prompt_speech=prompt_speech,
            ):
                buf = io.BytesIO()
                torchaudio.save(buf, chunk, sr, format="wav")
                yield buf.getvalue()
        else:
            for chunk in model.stream_sft(tts_text=text, spk_id=0):
                buf = io.BytesIO()
                torchaudio.save(buf, chunk, 22050, format="wav")
                yield buf.getvalue()

    def clone_voice(
        self,
        name: str,
        ref_audio: Path,
        ref_text: Optional[str] = None,
    ) -> VoiceProfile:
        """保存克隆音色的元信息（实际克隆在推理时执行）"""
        import shutil
        from tts_cli.config import get_config

        config = get_config()
        voices_dir = Path(config.voices_dir).expanduser()
        voice_dir = voices_dir / name
        voice_dir.mkdir(parents=True, exist_ok=True)

        # 复制参考音频到音色目录
        saved_audio = voice_dir / "reference.wav"
        shutil.copy2(ref_audio, saved_audio)

        # 保存元信息
        profile = VoiceProfile(
            name=name,
            engine=self.name,
            ref_audio_path=saved_audio,
            ref_text=ref_text,
        )
        profile.save(voice_dir / "profile.json")

        logger.info(f"克隆音色已保存: {name} -> {voice_dir}")
        return profile

    def _load_voice_profile(self, name: str) -> VoiceProfile:
        from tts_cli.config import get_config

        config = get_config()
        voices_dir = Path(config.voices_dir).expanduser()
        profile_path = voices_dir / name / "profile.json"

        if not profile_path.exists():
            raise FileNotFoundError(f"克隆音色不存在: {name}")

        return VoiceProfile.load(profile_path)

    def list_voices(self) -> list[VoiceInfo]:
        """列出预置音色"""
        # CosyVoice 预置音色列表（从模型获取）
        try:
            model = self.model
            speakers = model.list_available_spks()
            return [
                VoiceInfo(name=s, engine=self.name, is_cloned=False)
                for s in speakers
            ]
        except Exception:
            return []

    def is_available(self) -> bool:
        model_dir = Path(self.config.get("model_dir", "")).expanduser()
        return model_dir.exists() and any(model_dir.iterdir())

    def warmup(self) -> None:
        """预加载模型"""
        _ = self.model
```

### 7.3 Edge-TTS 引擎适配 (`engines/edge.py`)

```python
import asyncio
import logging
from pathlib import Path
from typing import Optional

from tts_cli.engines.base import TTSEngine
from tts_cli.models.voice import VoiceProfile, VoiceInfo

logger = logging.getLogger(__name__)


class EdgeTTSEngine(TTSEngine):
    """
    Microsoft Edge TTS 引擎 — 在线 API，无需 GPU。

    特点：
    - 零部署成本，无需下载模型
    - 极低延迟（流式 HTTP）
    - 支持中文、英文等 40+ 语言
    - 不支持音色克隆
    - 需要网络连接
    """

    name = "edge"
    supports_cloning = False
    supports_streaming = True

    # 常用中文音色
    DEFAULT_VOICES = {
        "zh-CN-XiaoxiaoNeural": "中文女声（晓晓，推荐）",
        "zh-CN-XiaoyiNeural": "中文女声（晓伊）",
        "zh-CN-YunjianNeural": "中文男声（云健）",
        "zh-CN-YunxiNeural": "中文男声（云希）",
        "zh-CN-YunxiaNeural": "中文男声（云夏）",
        "zh-CN-YunyangNeural": "中文男声（云扬，新闻风格）",
        "en-US-JennyNeural": "英文女声（Jenny）",
        "en-US-GuyNeural": "英文男声（Guy）",
        "ja-JP-NanamiNeural": "日文女声（Nanami）",
    }

    def synthesize(
        self,
        text: str,
        output: Path,
        voice: Optional[str] = None,
        ref_audio: Optional[Path] = None,
        ref_text: Optional[str] = None,
        speed: float = 1.0,
        language: Optional[str] = None,
        stream: bool = False,
    ) -> Path:
        import edge_tts

        voice = voice or "zh-CN-XiaoxiaoNeural"
        rate = self._speed_to_rate(speed)

        async def _run():
            communicate = edge_tts.Communicate(text, voice, rate=rate)
            await communicate.save(str(output))

        asyncio.run(_run())
        return output

    def _speed_to_rate(self, speed: float) -> str:
        """将 speed 倍率转换为 edge-tts rate 格式"""
        if speed == 1.0:
            return "+0%"
        percentage = int((speed - 1.0) * 100)
        return f"{'+' if percentage >= 0 else ''}{percentage}%"

    def clone_voice(self, name, ref_audio, ref_text=None):
        raise NotImplementedError("edge-tts 不支持音色克隆")

    def list_voices(self) -> list[VoiceInfo]:
        return [
            VoiceInfo(name=name, engine=self.name, is_cloned=False,
                      description=desc)
            for name, desc in self.DEFAULT_VOICES.items()
        ]

    def is_available(self) -> bool:
        """edge-tts 只需网络即可"""
        try:
            import edge_tts
            return True
        except ImportError:
            return False
```

### 7.4 引擎注册表 (`engines/registry.py`)

```python
from typing import Optional

from tts_cli.engines.base import TTSEngine


_ENGINES: dict[str, type[TTSEngine]] = {}


def register_engine(cls: type[TTSEngine]) -> type[TTSEngine]:
    """注册引擎的装饰器"""
    _ENGINES[cls.name] = cls
    return cls


def get_engine(name: str, config: Optional[dict] = None) -> TTSEngine:
    """根据名称获取引擎实例"""
    if name not in _ENGINES:
        raise ValueError(
            f"未知引擎: {name}。可用引擎: {', '.join(_ENGINES.keys())}"
        )
    return _ENGINES[name](config or {})


def list_engines() -> list[str]:
    """列出所有已注册引擎"""
    return list(_ENGINES.keys())


def get_default_engine(config: Optional[dict] = None) -> TTSEngine:
    """获取默认引擎（优先 CosyVoice，fallback Edge-TTS）"""
    for name in ["cosyvoice", "edge"]:
        if name in _ENGINES:
            engine = get_engine(name, config)
            if engine.is_available():
                return engine

    raise RuntimeError("没有可用的 TTS 引擎。请安装依赖或下载模型。")


# 注册引擎
from tts_cli.engines.cosyvoice import CosyVoiceEngine
from tts_cli.engines.edge import EdgeTTSEngine

register_engine(CosyVoiceEngine)
register_engine(EdgeTTSEngine)
```

### 7.5 数据模型 (`models/voice.py`)

```python
from pathlib import Path
from typing import Optional

from pydantic import BaseModel


class VoiceInfo(BaseModel):
    """音色信息（只读展示用）"""
    name: str
    engine: str
    is_cloned: bool = False
    description: Optional[str] = None
    language: Optional[str] = None


class VoiceProfile(BaseModel):
    """克隆音色配置（持久化到磁盘）"""
    name: str
    engine: str
    ref_audio_path: Path
    ref_text: Optional[str] = None
    sample_rate: int = 24000
    duration_seconds: Optional[float] = None

    def save(self, path: Path) -> None:
        """保存到 JSON 文件"""
        path.write_text(self.model_dump_json(indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "VoiceProfile":
        """从 JSON 文件加载"""
        return cls.model_validate_json(path.read_text(encoding="utf-8"))
```

### 7.6 音频后处理 (`services/audio_io.py`)

```python
from pathlib import Path
from typing import Optional


def convert_format(
    input_path: Path,
    output_path: Path,
    format: str = "wav",
    sample_rate: int = 24000,
    normalize: bool = True,
    target_db: float = -3.0,
) -> Path:
    """
    音频格式转换与后处理。

    支持格式：wav, mp3, flac, ogg
    """
    from pydub import AudioSegment
    from pydub.effects import normalize as normalize_audio

    audio = AudioSegment.from_file(str(input_path))

    # 重采样
    if audio.frame_rate != sample_rate:
        audio = audio.set_frame_rate(sample_rate)

    # 归一化
    if normalize:
        audio = normalize_audio(audio)

    # 转换格式
    output_path.parent.mkdir(parents=True, exist_ok=True)
    audio.export(str(output_path), format=format)

    return output_path


def get_audio_duration(path: Path) -> float:
    """获取音频时长（秒）"""
    from pydub import AudioSegment
    audio = AudioSegment.from_file(str(path))
    return len(audio) / 1000.0


def validate_ref_audio(path: Path, min_seconds: float = 3.0,
                       max_seconds: float = 60.0) -> None:
    """
    校验参考音频是否符合要求。

    Raises:
        ValueError: 音频不符合要求
    """
    if not path.exists():
        raise FileNotFoundError(f"音频文件不存在: {path}")

    duration = get_audio_duration(path)

    if duration < min_seconds:
        raise ValueError(
            f"参考音频过短: {duration:.1f}s，至少需要 {min_seconds}s"
        )
    if duration > max_seconds:
        raise ValueError(
            f"参考音频过长: {duration:.1f}s，最多 {max_seconds}s"
        )
```

### 7.7 文本预处理 (`utils/text.py`)

```python
import re
from typing import Generator


def split_text(text: str, max_length: int = 300) -> list[str]:
    """
    将长文本按句子分割为适合 TTS 合成的片段。

    分割策略：
    1. 按标点断句（中英文句号、问号、感叹号）
    2. 合并短句直到接近 max_length
    3. 超长无标点文本强制分割
    """
    # 按句子分割
    sentences = re.split(r'([。！？!?；\n])', text)
    segments: list[str] = []
    current = ""

    for i, s in enumerate(sentences):
        current += s
        # 标点后断句
        if i % 2 == 1 or len(current) >= max_length:
            stripped = current.strip()
            if stripped:
                segments.append(stripped)
            current = ""

    if current.strip():
        segments.append(current.strip())

    return segments


def clean_text(text: str) -> str:
    """清理文本中的特殊字符和多余空白"""
    # 去除多余空白
    text = re.sub(r'\s+', ' ', text)
    # 去除 Markdown 标记
    text = re.sub(r'[*#`_~]', '', text)
    return text.strip()
```

### 7.8 配置管理 (`config.py`)

```python
from pathlib import Path
from typing import Optional

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigFilePath


class CosyVoiceEngineConfig(BaseModel):
    model_dir: str = "~/.tts-cli/models/cosyvoice"
    model_version: str = "3.0"
    device: str = "auto"       # auto / cuda / cpu / mps
    streaming: bool = False


class EdgeEngineConfig(BaseModel):
    rate: str = "+0%"
    volume: str = "+0%"


class PostProcessConfig(BaseModel):
    sample_rate: int = 24000
    normalize: bool = True
    target_db: float = -3.0


class AppConfig(BaseSettings):
    """全局配置"""

    engine: str = "cosyvoice"
    default_voice: Optional[str] = None
    output_format: str = "wav"
    voices_dir: str = "~/.tts-cli/voices"

    engines: dict[str, dict] = {
        "cosyvoice": CosyVoiceEngineConfig().model_dump(),
        "edge": EdgeEngineConfig().model_dump(),
    }

    postprocess: PostProcessConfig = PostProcessConfig()

    model_config = SettingsConfigFilePath(
        "~/.tts-cli/config.yaml",
        yaml_file=True,
        env_prefix="TTS_",
    )


_config: Optional[AppConfig] = None


def get_config() -> AppConfig:
    global _config
    if _config is None:
        _config = AppConfig()  # type: ignore
    return _config


def save_config(config: AppConfig) -> None:
    """保存配置到文件"""
    import yaml

    config_path = Path("~/.tts-cli/config.yaml").expanduser()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(
        yaml.dump(config.model_dump(), default_flow_style=False, allow_unicode=True),
        encoding="utf-8",
    )
```

## 八、CLI 入口实现 (`cli.py`)

```python
import typer
from rich.console import Console
from rich.table import Table
from pathlib import Path
from typing import Optional

app = typer.Typer(
    name="tts",
    help="🎙️ 文字转语音 CLI — 支持 zero-shot 音色克隆",
    no_args_is_help=True,
    rich_markup_mode="rich",
)
console = Console()


@app.command()
def speak(
    text: Optional[str] = typer.Argument(None, help="要合成的文本"),
    file: Optional[Path] = typer.Option(None, "--file", "-F", help="从文件读取文本"),
    voice: Optional[str] = typer.Option(None, "--voice", "-v", help="音色名称"),
    ref_audio: Optional[Path] = typer.Option(None, "--ref-audio", help="参考音频（临时克隆）"),
    ref_text: Optional[str] = typer.Option(None, "--ref-text", help="参考音频对应文本"),
    engine: Optional[str] = typer.Option(None, "--engine", "-e", help="TTS 引擎"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="输出文件路径"),
    format: str = typer.Option("wav", "--format", "-f", help="输出格式: wav/mp3/flac"),
    stream: bool = typer.Option(False, "--stream", "-s", help="流式输出到扬声器"),
    speed: float = typer.Option(1.0, "--speed", help="语速倍率 (0.5-2.0)"),
    language: Optional[str] = typer.Option(None, "--lang", "-l", help="语言代码"),
):
    """文字转语音"""
    from tts_cli.config import get_config
    from tts_cli.engines.registry import get_engine, get_default_engine

    # 获取文本
    if text is None and file is None:
        console.print("[red]错误: 请提供文本或指定 --file[/red]")
        raise typer.Exit(1)

    if file:
        text = file.read_text(encoding="utf-8")

    config = get_config()

    # 确定引擎
    engine_name = engine or config.engine
    engine_config = config.engines.get(engine_name, {})
    tts_engine = get_engine(engine_name, engine_config)

    # 确定输出路径
    if output is None:
        output = Path(f"output.{format}")

    # 执行合成
    with console.status(f"[bold green]正在合成语音 ({engine_name})..."):
        result = tts_engine.synthesize(
            text=text,
            output=output,
            voice=voice or config.default_voice,
            ref_audio=ref_audio,
            ref_text=ref_text,
            speed=speed,
            language=language,
            stream=stream,
        )

    console.print(f"[green]✓[/green] 语音已保存到: {result}")


@app.command()
def clone(
    name: Optional[str] = typer.Option(None, "--name", "-n", help="音色名称"),
    ref_audio: Optional[Path] = typer.Option(None, "--ref-audio", help="参考音频文件"),
    ref_text: Optional[str] = typer.Option(None, "--ref-text", help="参考音频对应文本"),
    list_voices: bool = typer.Option(False, "--list", "-l", help="列出已保存的克隆音色"),
    delete: Optional[str] = typer.Option(None, "--delete", "-d", help="删除指定音色"),
):
    """管理克隆音色"""
    from tts_cli.engines.registry import get_engine
    from tts_cli.config import get_config

    config = get_config()

    if list_voices:
        _list_cloned_voices(config)
        return

    if delete:
        _delete_voice(delete, config)
        return

    if not name or not ref_audio:
        console.print("[red]错误: 克隆音色需要 --name 和 --ref-audio[/red]")
        raise typer.Exit(1)

    engine = get_engine("cosyvoice", config.engines.get("cosyvoice", {}))

    with console.status("[bold green]正在创建克隆音色..."):
        profile = engine.clone_voice(name, ref_audio, ref_text)

    console.print(f"[green]✓[/green] 克隆音色已保存: {profile.name}")
    console.print(f"  参考音频: {profile.ref_audio_path}")


@app.command(name="list")
def list_cmd(
    engine: Optional[str] = typer.Option(None, "--engine", "-e", help="按引擎筛选"),
    cloned: bool = typer.Option(False, "--cloned", help="仅显示克隆音色"),
):
    """列出可用音色"""
    from tts_cli.config import get_config
    from tts_cli.engines.registry import list_engines, get_engine

    config = get_config()
    table = Table(title="可用音色")
    table.add_column("名称", style="cyan")
    table.add_column("引擎", style="green")
    table.add_column("类型", style="yellow")
    table.add_column("说明")

    if cloned:
        _list_cloned_voices(config)
        return

    engines_to_list = [engine] if engine else list_engines()

    for eng_name in engines_to_list:
        eng_config = config.engines.get(eng_name, {})
        eng = get_engine(eng_name, eng_config)

        for v in eng.list_voices():
            table.add_row(v.name, v.engine, "克隆" if v.is_cloned else "预置",
                          v.description or "")

    console.print(table)
    console.print("\n[bold]已保存的克隆音色:[/bold]")
    _list_cloned_voices(config, as_table=True)


@app.command()
def config_cmd(
    action: str = typer.Argument("show", help="show / set"),
    key: Optional[str] = typer.Argument(None, help="配置键"),
    value: Optional[str] = typer.Argument(None, help="配置值"),
):
    """查看或修改配置"""
    from tts_cli.config import get_config, save_config

    cfg = get_config()

    if action == "show":
        console.print(cfg.model_dump_json(indent=2))
    elif action == "set":
        if not key or value is None:
            console.print("[red]用法: tts config set <key> <value>[/red]")
            raise typer.Exit(1)
        setattr(cfg, key, value)
        save_config(cfg)
        console.print(f"[green]✓[/green] {key} = {value}")
    else:
        console.print(f"[red]未知操作: {action}[/red]")


@app.command()
def download(
    engine: str = typer.Argument("cosyvoice", help="引擎名称"),
    version: str = typer.Option("3.0", "--version", help="模型版本"),
    directory: Optional[Path] = typer.Option(None, "--dir", help="存储目录"),
):
    """下载模型权重"""
    from tts_cli.config import get_config
    from tts_cli.utils.download import download_cosyvoice_model

    config = get_config()

    if engine == "cosyvoice":
        target_dir = directory or Path(
            config.engines.get("cosyvoice", {}).get("model_dir",
                                                     "~/.tts-cli/models/cosyvoice")
        )
        download_cosyvoice_model(version, target_dir)
    else:
        console.print(f"[red]引擎 '{engine}' 不需要下载模型[/red]")


def _list_cloned_voices(config, as_table: bool = True):
    """列出已保存的克隆音色"""
    from tts_cli.models.voice import VoiceProfile

    voices_dir = Path(config.voices_dir).expanduser()
    if not voices_dir.exists():
        console.print("[dim]暂无克隆音色[/dim]")
        return

    if as_table:
        table = Table(title="克隆音色")
        table.add_column("名称", style="cyan")
        table.add_column("引擎", style="green")
        table.add_column("参考文本", style="yellow")

        for voice_dir in sorted(voices_dir.iterdir()):
            if voice_dir.is_dir():
                profile_path = voice_dir / "profile.json"
                if profile_path.exists():
                    profile = VoiceProfile.load(profile_path)
                    table.add_row(
                        profile.name,
                        profile.engine,
                        (profile.ref_text or "")[:50],
                    )

        console.print(table)
    else:
        for voice_dir in sorted(voices_dir.iterdir()):
            if voice_dir.is_dir():
                console.print(f"  • {voice_dir.name}")


def _delete_voice(name: str, config):
    """删除克隆音色"""
    import shutil

    voices_dir = Path(config.voices_dir).expanduser()
    voice_dir = voices_dir / name

    if not voice_dir.exists():
        console.print(f"[red]音色不存在: {name}[/red]")
        raise typer.Exit(1)

    shutil.rmtree(voice_dir)
    console.print(f"[green]✓[/green] 已删除音色: {name}")


if __name__ == "__main__":
    app()
```

## 九、模型下载 (`utils/download.py`)

```python
import logging
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.progress import Progress

console = Console()
logger = logging.getLogger(__name__)

MODEL_IDS = {
    "3.0": "FunAudioLLM/Fun-CosyVoice3-0.5B-2512",
    "2.0": "FunAudioLLM/CosyVoice2-0.5B",
    "1.0": "FunAudioLLM/CosyVoice-300M",
}


def download_cosyvoice_model(
    version: str = "3.0",
    target_dir: Optional[Path] = None,
) -> Path:
    """
    从 ModelScope / HuggingFace 下载 CosyVoice 模型。

    Args:
        version: 模型版本 ("1.0", "2.0", "3.0")
        target_dir: 存储目录（默认 ~/.tts-cli/models/cosyvoice）

    Returns:
        模型目录路径
    """
    if version not in MODEL_IDS:
        raise ValueError(f"不支持版本: {version}，可用: {list(MODEL_IDS.keys())}")

    model_id = MODEL_IDS[version]
    target_dir = (target_dir or Path("~/.tts-cli/models/cosyvoice")).expanduser()
    target_dir.mkdir(parents=True, exist_ok=True)

    console.print(f"[bold]下载 CosyVoice {version} ({model_id})[/bold]")
    console.print(f"存储路径: {target_dir}")

    # 优先使用 ModelScope（国内更快）
    try:
        from modelscope import snapshot_download

        with console.status("[bold green]下载中..."):
            snapshot_download(
                model_id,
                local_dir=str(target_dir),
            )

        console.print(f"[green]✓[/green] 模型下载完成: {target_dir}")
        return target_dir

    except ImportError:
        console.print("[yellow]modelscope 未安装，尝试 HuggingFace...[/yellow]")

    try:
        from huggingface_hub import snapshot_download as hf_download

        hf_download(
            model_id,
            local_dir=str(target_dir),
        )
        console.print(f"[green]✓[/green] 模型下载完成: {target_dir}")
        return target_dir

    except ImportError:
        console.print(
            "[red]请安装 modelscope 或 huggingface_hub: "
            "pip install modelscope[/red]"
        )
        raise
```

## 十、pyproject.toml

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "tts-cli"
version = "0.1.0"
description = "文字转语音 CLI — 支持 zero-shot 音色克隆"
readme = "README.md"
license = "MIT"
requires-python = ">=3.10"
authors = [
    { name = "Your Name" },
]

dependencies = [
    "typer>=0.12.0",
    "rich>=13.0.0",
    "pydantic>=2.0",
    "pydantic-settings>=2.0",
    "pyyaml>=6.0",
    "pydub>=0.25.1",
    "soundfile>=0.12.0",
    "platformdirs>=4.0.0",
    "edge-tts>=6.1.0",
    "httpx>=0.27.0",
]

[project.optional-dependencies]
cosyvoice = [
    "torch>=2.0.0",
    "torchaudio>=2.0.0",
    "modelscope>=1.10.0",
    "huggingface-hub>=0.20.0",
]
dev = [
    "pytest>=8.0",
    "pytest-cov>=5.0",
    "ruff>=0.5.0",
]

[project.scripts]
tts = "tts_cli.cli:app"

[tool.hatch.build.targets.wheel]
packages = ["src/tts_cli"]

[tool.ruff]
line-length = 88
target-version = "py310"
```

## 十一、典型使用流程

### 11.1 安装

```bash
# 基础安装（仅 edge-tts 引擎）
pip install -e .

# 安装 CosyVoice 支持
pip install -e ".[cosyvoice]"

# 从 CosyVoice 源码安装（推荐）
git clone https://github.com/FunAudioLLM/CosyVoice.git
cd CosyVoice && pip install -r requirements.txt
cd ../audio && pip install -e ".[cosyvoice]"
```

### 11.2 快速上手

```bash
# 1. 下载 CosyVoice 模型
tts download cosyvoice

# 2. 用默认音色合成
tts speak "你好，这是一个测试" -o test.wav

# 3. 从参考音频克隆音色
tts clone --name my-voice --ref-audio ./my-sample.wav --ref-text "这是我的声音"

# 4. 用克隆音色合成
tts speak "现在用我的声音说话了" --voice my-voice -o cloned.wav

# 5. 临时克隆（不保存）
tts speak "临时克隆" --ref-audio ./sample.wav --ref-text "参考文本" -o temp.wav

# 6. 快速合成（无需 GPU）
tts speak "快速合成" --engine edge -o fast.wav
```

### 11.3 长文本合成

```bash
# 从文件读取，自动分段合成
tts speak --file article.txt --voice my-voice --format mp3 -o article.mp3

# 调整语速
tts speak "说得快一点" --speed 1.3 -o fast.wav
tts speak "说得慢一点" --speed 0.7 -o slow.wav
```

## 十二、扩展性设计

### 12.1 添加新引擎

只需 3 步：

1. 在 `engines/` 下创建新文件（如 `engines/fish_speech.py`）
2. 继承 `TTSEngine` 并实现所有抽象方法
3. 在 `registry.py` 中 `register_engine(FishSpeechEngine)`

### 12.2 未来可扩展方向

| 方向 | 说明 |
|------|------|
| 流式播放 | 集成 `sounddevice` / `pyaudio` 实现实时音频播放 |
| API 服务 | 添加 `tts serve` 命令，启动 FastAPI WebSocket 服务 |
| SSML 支持 | 解析 SSML 标签，控制停顿、重音、语速 |
| 批量合成 | 支持目录级输入，自动命名输出 |
| 音色市场 | 支持从远程仓库下载/分享克隆音色 |
| GPU 自动调度 | 多引擎场景下，自动根据 GPU 显存选择引擎 |
| 音频后处理 | 集成降噪（RNNoise）、响度归一化（LUFS） |

## 十三、关键设计决策记录

| # | 决策 | 选择 | 备选 | 理由 |
|---|------|------|------|------|
| 1 | 核心引擎 | CosyVoice 3.0 | Fish Speech, GPT-SoVITS | 中文最佳、Apache 2.0、轻量 0.5B |
| 2 | 轻量引擎 | edge-tts | ChatTTS, MeloTTS | 零部署、极快、中文好 |
| 3 | CLI 框架 | Typer | Click, argparse | type hints、现代、简洁 |
| 4 | 引擎架构 | 策略模式 + 注册表 | 简单 if-else | 可扩展、松耦合 |
| 5 | 克隆方式 | Zero-shot (推理时) | 预训练 fine-tune | 无需训练、即时可用 |
| 6 | 配置管理 | Pydantic Settings | configparser, YAML only | 类型安全、多层优先级 |
| 7 | 音频处理 | pydub | torchaudio-only | pydub 支持更多格式转换 |
| 8 | 模型分发 | ModelScope + HF | 自建 CDN | 国内 ModelScope 快，HF 兜底 |
