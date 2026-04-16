import asyncio
import logging
from pathlib import Path
from typing import Optional

from tts_cli.engines.base import TTSEngine
from tts_cli.models.voice import VoiceInfo, VoiceProfile

logger = logging.getLogger(__name__)


class EdgeTTSEngine(TTSEngine):
    name = "edge"
    supports_cloning = False
    supports_streaming = True

    def __init__(self, config: dict | None = None) -> None:
        self.config = config or {}

    DEFAULT_VOICES: dict[str, str] = {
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

        async def _run() -> None:
            communicate = edge_tts.Communicate(text, voice, rate=rate)
            await communicate.save(str(output))

        asyncio.run(_run())
        return output

    def _speed_to_rate(self, speed: float) -> str:
        if speed == 1.0:
            return "+0%"
        percentage = int((speed - 1.0) * 100)
        return f"{'+' if percentage >= 0 else ''}{percentage}%"

    def clone_voice(
        self, name: str, ref_audio: Path, ref_text: Optional[str] = None
    ) -> VoiceProfile:
        raise NotImplementedError("edge-tts 不支持音色克隆")

    def list_voices(self) -> list[VoiceInfo]:
        return [
            VoiceInfo(name=name, engine=self.name, is_cloned=False, description=desc)
            for name, desc in self.DEFAULT_VOICES.items()
        ]

    def is_available(self) -> bool:
        try:
            import edge_tts  # noqa: F401

            return True
        except ImportError:
            return False
