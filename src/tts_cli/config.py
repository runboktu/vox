from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel


class CosyVoiceEngineConfig(BaseModel):
    model_dir: str = "~/.tts-cli/models/cosyvoice"
    model_version: str = "3.0"
    device: str = "auto"
    streaming: bool = False


class EdgeEngineConfig(BaseModel):
    rate: str = "+0%"
    volume: str = "+0%"


class PostProcessConfig(BaseModel):
    sample_rate: int = 24000
    normalize: bool = True
    target_db: float = -3.0


DEFAULT_CONFIG_PATH = Path("~/.tts-cli/config.yaml")


class AppConfig(BaseModel):
    engine: str = "edge"
    default_voice: str | None = None
    output_format: str = "wav"
    voices_dir: str = "~/.tts-cli/voices"
    engines: dict[str, dict[str, Any]] = {}
    postprocess: PostProcessConfig = PostProcessConfig()

    def __init__(self, **data: Any) -> None:
        if "engines" not in data:
            data["engines"] = {
                "cosyvoice": CosyVoiceEngineConfig().model_dump(),
                "edge": EdgeEngineConfig().model_dump(),
            }
        super().__init__(**data)


_config: AppConfig | None = None


def _load_from_file() -> dict[str, Any]:
    config_path = DEFAULT_CONFIG_PATH.expanduser()
    if config_path.exists():
        return yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    return {}


def get_config() -> AppConfig:
    global _config
    if _config is None:
        file_data = _load_from_file()
        _config = AppConfig(**file_data)
    return _config


def save_config(config: AppConfig) -> None:
    config_path = DEFAULT_CONFIG_PATH.expanduser()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(
        yaml.dump(config.model_dump(), default_flow_style=False, allow_unicode=True),
        encoding="utf-8",
    )
