from abc import ABC, abstractmethod
from pathlib import Path
from typing import Generator

from tts_cli.models.voice import VoiceInfo, VoiceProfile


class TTSEngine(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    @abstractmethod
    def supports_cloning(self) -> bool: ...

    @property
    @abstractmethod
    def supports_streaming(self) -> bool: ...

    @abstractmethod
    def synthesize(
        self,
        text: str,
        output: Path,
        voice: str | None = None,
        ref_audio: Path | None = None,
        ref_text: str | None = None,
        speed: float = 1.0,
        language: str | None = None,
        stream: bool = False,
    ) -> Path: ...

    def synthesize_stream(
        self,
        text: str,
        voice: str | None = None,
        ref_audio: Path | None = None,
        ref_text: str | None = None,
        speed: float = 1.0,
        language: str | None = None,
    ) -> Generator[bytes, None, None]:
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
        ref_text: str | None = None,
    ) -> VoiceProfile: ...

    @abstractmethod
    def list_voices(self) -> list[VoiceInfo]: ...

    @abstractmethod
    def is_available(self) -> bool: ...

    def warmup(self) -> None:
        pass
