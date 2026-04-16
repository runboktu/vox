from pathlib import Path

from tts_cli.engines.base import TTSEngine
from tts_cli.engines.cosyvoice import CosyVoiceEngine
from tts_cli.engines.edge import EdgeTTSEngine

_ENGINES: dict[str, type[TTSEngine]] = {
    CosyVoiceEngine.name: CosyVoiceEngine,
    EdgeTTSEngine.name: EdgeTTSEngine,
}


def get_engine(name: str, config: dict | None = None) -> TTSEngine:
    if name not in _ENGINES:
        raise ValueError(f"未知引擎: {name}。可用引擎: {', '.join(_ENGINES.keys())}")
    return _ENGINES[name](config or {})


def list_engines() -> list[str]:
    return list(_ENGINES.keys())


def get_default_engine(config: dict | None = None) -> TTSEngine:
    for name in ["cosyvoice", "edge"]:
        if name in _ENGINES:
            engine = get_engine(name, config)
            if engine.is_available():
                return engine

    raise RuntimeError("没有可用的 TTS 引擎。请安装依赖或下载模型。")
