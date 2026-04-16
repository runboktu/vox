from pathlib import Path

from pydantic import BaseModel


class VoiceInfo(BaseModel):
    name: str
    engine: str
    is_cloned: bool = False
    description: str | None = None
    language: str | None = None


class VoiceProfile(BaseModel):
    name: str
    engine: str
    ref_audio_path: Path
    ref_text: str | None = None
    sample_rate: int = 24000
    duration_seconds: float | None = None

    def save(self, path: Path) -> None:
        path.write_text(self.model_dump_json(indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "VoiceProfile":
        return cls.model_validate_json(path.read_text(encoding="utf-8"))
