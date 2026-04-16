from pathlib import Path

from tts_cli.config import get_config
from tts_cli.engines.registry import get_engine
from tts_cli.models.voice import VoiceProfile
from tts_cli.services.audio_io import validate_ref_audio


class Cloner:
    def clone_voice(
        self,
        name: str,
        ref_audio: Path,
        ref_text: str | None = None,
    ) -> VoiceProfile:
        validate_ref_audio(ref_audio)

        config = get_config()
        engine_config = config.engines.get("cosyvoice", {})
        engine = get_engine("cosyvoice", engine_config)

        return engine.clone_voice(name, ref_audio, ref_text)

    def list_cloned_voices(self) -> list[VoiceProfile]:
        config = get_config()
        voices_dir = Path(config.voices_dir).expanduser()
        profiles: list[VoiceProfile] = []

        if not voices_dir.exists():
            return profiles

        for voice_dir in sorted(voices_dir.iterdir()):
            if voice_dir.is_dir():
                profile_path = voice_dir / "profile.json"
                if profile_path.exists():
                    profiles.append(VoiceProfile.load(profile_path))

        return profiles

    def delete_voice(self, name: str) -> None:
        import shutil

        config = get_config()
        voices_dir = Path(config.voices_dir).expanduser()
        voice_dir = voices_dir / name

        if not voice_dir.exists():
            raise FileNotFoundError(f"音色不存在: {name}")

        shutil.rmtree(voice_dir)
