"""TTS CLI — 文字转语音命令行工具，支持 zero-shot 音色克隆。"""

import sys
from pathlib import Path

_VENDOR_DIR = Path(__file__).resolve().parent.parent.parent / "vendor" / "CosyVoice"
if _VENDOR_DIR.is_dir() and str(_VENDOR_DIR) not in sys.path:
    sys.path.insert(0, str(_VENDOR_DIR))

__version__ = "0.1.0"
