# vox 安装问题记录

本文档记录安装和使用 `vox` 过程中遇到的所有问题及解决方案。

---

## 1. `ModuleNotFoundError: No module named 'cosyvoice'`

### 触发命令
```bash
vox speak "你好，世界"
```

### 原因
默认引擎配置为 `cosyvoice`，但 `cosyvoice` Python 包未安装。`Synthesizer` 没有检查引擎是否可用就直接使用了。

### 解决
- **临时**：`vox speak "你好，世界" --engine edge`
- **代码修复**：
  - `Synthesizer.__init__` 增加引擎可用性检查，不可用时自动 fallback 到 edge
  - `CosyVoiceEngine.is_available()` 增加 `import cosyvoice` 检查（之前只检查模型目录）
  - 默认引擎从 `cosyvoice` 改为 `edge`

---

## 2. `setuptools 82+` 移除了 `pkg_resources`

### 报错
```
ModuleNotFoundError: No module named 'pkg_resources'
```

### 原因
`setuptools >= 82` 移除了 `pkg_resources` 模块，但 CosyVoice 的部分依赖（如 `pyworld`）仍在使用它。

### 解决
```bash
pip install "setuptools<81"
```

---

## 3. CosyVoice 依赖安装（逐个缺失）

CosyVoice 不是标准 pip 包，需从 GitHub 源码安装。以下依赖需逐个安装：

| 依赖 | 安装命令 | 说明 |
|------|---------|------|
| `torch` | `pip install torch torchaudio` | PyTorch，约 2-4 GB |
| `matcha-tts` | `pip install matcha-tts` | 网络超时可能需要重试 |
| `x-transformers` | `pip install x-transformers` | - |
| `onnxruntime` | `pip install onnxruntime` | - |
| `pyarrow` | `pip install pyarrow` | - |
| `diffusers` | `pip install diffusers` | - |
| `lightning` | `pip install lightning` | - |
| `wetext` | `pip install wetext` | - |
| `pyworld` | `pip install pyworld` | - |
| `torchcodec` | `pip install torchcodec` | torchaudio 新版本需要 |

### 更高效的做法
```bash
# 1. 安装核心依赖
pip install torch torchaudio

# 2. 安装 CosyVoice 的其他依赖（用其 requirements.txt）
git clone https://github.com/FunAudioLLM/CosyVoice.git
cd CosyVoice
pip install -r requirements.txt   # 注意：setuptools 需先降级
```

### 注意：Git Submodules
`git clone --depth 1` 不会拉取 `third_party/Matcha-TTS` 子模块。如果网络不好无法 `git submodule update --init`，可以单独 `pip install matcha-tts`。

---

## 4. CosyVoice 源码路径问题

### 原因
CosyVoice 没有标准 Python 包结构（无 `setup.py`/`pyproject.toml`），不能 `pip install`。需要将其加入 `sys.path`。

### 解决
1. 将 CosyVoice 源码放在 `vendor/CosyVoice/`
2. 在 `src/tts_cli/__init__.py` 中自动添加路径：
```python
import sys
from pathlib import Path

_VENDOR_DIR = Path(__file__).resolve().parent.parent.parent / "vendor" / "CosyVoice"
if _VENDOR_DIR.is_dir() and str(_VENDOR_DIR) not in sys.path:
    sys.path.insert(0, str(_VENDOR_DIR))
```

---

## 5. CosyVoice3 API 不匹配

### 报错
```
AttributeError: 'CosyVoice3' object has no attribute 'sft'
```

### 原因
代码中使用了 CosyVoice1 的 API（`sft`、`sft_zero_shot`），但模型是 CosyVoice3（API 为 `inference_sft`、`inference_zero_shot`）。

### 正确 API 对照

| 功能 | CosyVoice1 (旧) | CosyVoice3 (新) |
|------|-----------------|-----------------|
| 预置音色合成 | `model.sft(text, spk_id)` | `model.inference_sft(text, spk_id)` |
| 克隆合成 | `model.sft_zero_shot(...)` | `model.inference_zero_shot(...)` |
| 跨语言 | `model.sft_cross_lingual(...)` | `model.inference_cross_lingual(...)` |
| 指令合成 | - | `model.inference_instruct2(...)` |
| 列出音色 | `model.list_available_spks()` | `model.list_available_spks()` |

### 返回值格式
CosyVoice3 返回 **dict** 而非 tensor：
```python
# 正确
for result in model.inference_zero_shot(...):
    speech = result['tts_speech']  # dict key

# 错误（旧写法）
for speech in model.inference_zero_shot(...):
    torchaudio.save(...)  # speech 是 dict，不是 tensor
```

---

## 6. CosyVoice3 `prompt_text` 必须包含 `<|endofprompt|>`

### 报错
```
AssertionError: <|endofprompt|> not detected in CosyVoice3 text or prompt_text, check your input!
```

### 原因
CosyVoice3 的 `inference_zero_shot` 要求 `prompt_text` 参数必须包含 `<|endofprompt|>` 标记。官方示例格式：
```python
model.inference_zero_shot(
    '要合成的文本',
    'You are a helpful assistant.<|endofprompt|>参考音频里说的内容',
    'ref.wav'
)
```

### 解决
`_format_prompt_text()` 方法自动处理：
```python
def _format_prompt_text(self, ref_text):
    prefix = "You are a helpful assistant."
    if not ref_text:
        return f"{prefix}<|endofprompt|>"
    if "<|endofprompt|>" in ref_text:
        return ref_text
    return f"{prefix}<|endofprompt|>{ref_text}"
```

---

## 7. CosyVoice3 无预置音色

### 报错
```
KeyError: ''  (spk_id 为空字符串)
```

### 原因
CosyVoice3 模型（Fun-CosyVoice3-0.5B）的 `list_available_spks()` 返回空列表 `[]`，没有预置 speaker。必须提供参考音频才能使用。

### 解决
无参考音频时给出友好提示：
```
ValueError: CosyVoice3 没有预置音色，需要提供 --ref-audio 参考音频
或使用 edge 引擎: vox speak ... --engine edge
```

---

## 8. BFloat16 权重在 CPU 上不兼容

### 报错
```
RuntimeError: mat1 and mat2 must have the same dtype, but got Float and BFloat16
```

### 原因
CosyVoice3 的 LLM 组件（Qwen2）权重以 BFloat16 存储。`fp16=False` 参数只控制 autocast，不转换已有权重。在 CPU 上 BFloat16 autocast 不被支持。

### 解决
初始化后手动将子模块转为 float32：
```python
self._model = CosyVoice3(str(model_dir), fp16=False)
if not torch.cuda.is_available():
    self._model.model.llm.float()
    self._model.model.flow.float()
    self._model.model.hift.float()
```

注意：`CosyVoice3Model` 没有 `.float()` 方法，需要对 `llm`、`flow`、`hift` 三个子模块分别调用。

---

## 9. 参考音频格式问题

### 报错
```
RuntimeError: create_from_tensor ... video_tensor must be kUInt8
```

### 原因
`torchaudio.load()` 加载 MP3 文件返回 tensor，CosyVoice 内部的 `load_wav()` 函数会对 `prompt_wav` 参数再次调用 `torchaudio.load()`。传入 tensor 会导致 torchcodec 报错。

### 解决
CosyVoice 的 `prompt_wav` 参数需要**文件路径字符串**，不是 tensor。非 WAV 格式需预先转换：
```python
def _ensure_wav(self, audio_path: Path) -> Path:
    if audio_path.suffix.lower() == ".wav":
        return audio_path
    # 转换为 24kHz WAV
    speech, sr = torchaudio.load(str(audio_path))
    if sr != 24000:
        speech = torchaudio.functional.resample(speech, sr, 24000)
    wav_path = audio_path.with_suffix(".wav")
    torchaudio.save(str(wav_path), speech, 24000)
    return wav_path
```

**⚠️ 不要对参考音频做音量归一化**，会破坏 CosyVoice 的语音特征提取，导致生成乱音。

---

## 10. 音量归一化导致乱音

### 现象
生成的音频 RMS 从正常值（0.066）被放大到 0.214，波形失真，听起来是杂音。

### 原因
对参考音频做了 RMS 归一化（放大 3 倍），导致 CosyVoice 提取的语音特征（mel spectrogram、speech token）全部失真。

### 解决
**移除所有参考音频归一化逻辑**。直接传原始音频给 CosyVoice。

---

## 11. CosyVoice3 在 macOS CPU 上无法正常工作

### 现象
所有配置正确、代码无误，但生成的语音是乱音/杂音。

### 原因
CosyVoice3 的 Qwen2 LLM 组件权重是 BFloat16 训练的。CPU 上转为 float32 推理时，数值精度不足导致输出异常。这是上游限制，不是 vox 的 bug。

### 各环境状态

| 环境 | 状态 | 说明 |
|------|------|------|
| Linux + NVIDIA GPU (CUDA) | ✅ 正常 | 官方支持 |
| macOS + CPU (float32) | ❌ 乱音 | BFloat16→float32 精度丢失 |
| macOS + MPS (Apple GPU) | ❌ 报错 | 内部 CPU/GPU tensor 混合 |

### 建议
- macOS 用户使用 `--engine edge`（微软在线 TTS，完全正常）
- 需要 CosyVoice 克隆音色时，使用有 NVIDIA GPU 的 Linux 服务器

---

## 12. `ImportError: TorchCodec is required`

### 报错
```
ImportError: TorchCodec is required for load_with_torchcodec
```

### 原因
新版 `torchaudio` 默认使用 `torchcodec` 后端加载音频。

### 解决
```bash
pip install torchcodec
```

---

## 环境信息

- **系统**：macOS (Apple Silicon)
- **Python**：3.10.19 (pyenv)
- **PyTorch**：2.11.0
- **模型**：Fun-CosyVoice3-0.5B
- **模型来源**：ModelScope
