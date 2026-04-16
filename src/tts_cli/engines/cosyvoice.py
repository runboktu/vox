import logging
import shutil
from pathlib import Path
from typing import Generator

from tts_cli.engines.base import TTSEngine
from tts_cli.models.voice import VoiceInfo, VoiceProfile

logger = logging.getLogger(__name__)


def _torch_cuda_available() -> bool:
    try:
        import torch

        return torch.cuda.is_available()
    except ImportError:
        return False


class CosyVoiceEngine(TTSEngine):
    name = "cosyvoice"
    supports_cloning = True
    supports_streaming = True

    def __init__(self, config: dict) -> None:
        self.config = config
        self._model = None

    @property
    def model(self):
        if self._model is None:
            model_dir = Path(
                self.config.get("model_dir", "~/.tts-cli/models/cosyvoice")
            ).expanduser()
            if not model_dir.exists() or not any(model_dir.iterdir()):
                raise FileNotFoundError(
                    f"CosyVoice 模型未下载。请运行: tts download cosyvoice"
                )

            version = self.config.get("model_version", "3.0")

            if version == "3.0":
                from cosyvoice.cli.cosyvoice import CosyVoice3

                self._model = CosyVoice3(str(model_dir), fp16=False)
                if not _torch_cuda_available():
                    self._model.model.llm.float()
                    self._model.model.flow.float()
                    self._model.model.hift.float()
            elif version == "2.0":
                from cosyvoice.cli.cosyvoice import CosyVoice2

                self._model = CosyVoice2(str(model_dir))
            else:
                from cosyvoice.cli.cosyvoice import CosyVoice

                self._model = CosyVoice(str(model_dir))

            logger.info("CosyVoice %s 模型加载完成: %s", version, model_dir)

        return self._model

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
    ) -> Path:
        model = self.model

        if ref_audio:
            return self._synthesize_zero_shot(
                model, text, ref_audio, ref_text, output, stream
            )
        elif voice:
            profile = self._load_voice_profile(voice)
            return self._synthesize_zero_shot(
                model, text, profile.ref_audio_path, profile.ref_text, output, stream
            )
        else:
            return self._synthesize_default(model, text, output, stream)

    def _synthesize_zero_shot(
        self,
        model,
        text: str,
        ref_audio: Path,
        ref_text: str | None,
        output: Path,
        stream: bool,
    ) -> Path:
        import torchaudio

        ref_audio_wav = self._ensure_wav(ref_audio)
        prompt_text = self._format_prompt_text(ref_text)
        sample_rate = getattr(model, "sample_rate", 24000)

        if stream:
            for i, chunk in enumerate(
                model.inference_zero_shot(
                    tts_text=text,
                    prompt_text=prompt_text,
                    prompt_wav=str(ref_audio_wav),
                    stream=True,
                )
            ):
                chunk_path = output.parent / f"{output.stem}_{i}.wav"
                torchaudio.save(str(chunk_path), chunk["tts_speech"], sample_rate)
        else:
            for result in model.inference_zero_shot(
                tts_text=text,
                prompt_text=prompt_text,
                prompt_wav=str(ref_audio_wav),
                stream=False,
            ):
                torchaudio.save(str(output), result["tts_speech"], sample_rate)

        return output

    def _format_prompt_text(self, ref_text: str | None) -> str:
        prefix = "You are a helpful assistant."
        if not ref_text:
            return f"{prefix}<|endofprompt|>"
        if "<|endofprompt|>" in ref_text:
            return ref_text
        return f"{prefix}<|endofprompt|>{ref_text}"

    def _ensure_wav(self, audio_path: Path) -> Path:
        if audio_path.suffix.lower() == ".wav":
            return audio_path
        import torchaudio

        wav_path = audio_path.with_suffix(".wav")
        speech, sr = torchaudio.load(str(audio_path))
        if sr != 24000:
            speech = torchaudio.functional.resample(speech, sr, 24000)
            sr = 24000
        torchaudio.save(str(wav_path), speech, sr)
        return wav_path

    def _synthesize_default(self, model, text: str, output: Path, stream: bool) -> Path:
        import torchaudio

        spk_id = self._get_first_spk_id(model)
        if not spk_id:
            raise ValueError(
                "CosyVoice3 没有预置音色，需要提供 --ref-audio 参考音频或 "
                "使用 --voice 指定已保存的克隆音色。\n"
                "或使用 edge 引擎: tts speak ... --engine edge"
            )

        if stream:
            for i, chunk in enumerate(
                model.inference_sft(tts_text=text, spk_id=spk_id, stream=True)
            ):
                chunk_path = output.parent / f"{output.stem}_{i}.wav"
                torchaudio.save(str(chunk_path), chunk, 22050)
        else:
            for speech in model.inference_sft(
                tts_text=text, spk_id=spk_id, stream=False
            ):
                torchaudio.save(str(output), speech, 22050)

        return output

    def _get_first_spk_id(self, model) -> str:
        try:
            spks = model.list_available_spks()
            return spks[0] if spks else ""
        except Exception:
            return ""

    def synthesize_stream(
        self,
        text: str,
        voice: str | None = None,
        ref_audio: Path | None = None,
        ref_text: str | None = None,
        speed: float = 1.0,
        language: str | None = None,
    ) -> Generator[bytes, None, None]:
        import io

        import torchaudio

        model = self.model

        if ref_audio or voice:
            if voice:
                profile = self._load_voice_profile(voice)
                ref_audio_path = profile.ref_audio_path
                prompt_text = profile.ref_text or ""
            else:
                ref_audio_path = ref_audio  # type: ignore
                prompt_text = ref_text or ""

            prompt_speech, sr = torchaudio.load(str(ref_audio_path))

            for chunk in model.inference_zero_shot(
                tts_text=text,
                prompt_text=prompt_text,
                prompt_wav=prompt_speech,
                stream=True,
            ):
                buf = io.BytesIO()
                torchaudio.save(buf, chunk, sr, format="wav")
                yield buf.getvalue()
        else:
            spk_id = self._get_first_spk_id(model)
            for chunk in model.inference_sft(tts_text=text, spk_id=spk_id, stream=True):
                buf = io.BytesIO()
                torchaudio.save(buf, chunk, 22050, format="wav")
                yield buf.getvalue()

    def clone_voice(
        self,
        name: str,
        ref_audio: Path,
        ref_text: str | None = None,
    ) -> VoiceProfile:
        from tts_cli.config import get_config

        config = get_config()
        voices_dir = Path(config.voices_dir).expanduser()
        voice_dir = voices_dir / name
        voice_dir.mkdir(parents=True, exist_ok=True)

        saved_audio = voice_dir / "reference.wav"
        shutil.copy2(ref_audio, saved_audio)

        profile = VoiceProfile(
            name=name,
            engine=self.name,
            ref_audio_path=saved_audio,
            ref_text=ref_text,
        )
        profile.save(voice_dir / "profile.json")

        logger.info("克隆音色已保存: %s -> %s", name, voice_dir)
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
        try:
            model = self.model
            speakers = model.list_available_spks()
            return [
                VoiceInfo(name=s, engine=self.name, is_cloned=False) for s in speakers
            ]
        except Exception:
            return []

    def is_available(self) -> bool:
        try:
            import cosyvoice  # noqa: F401
        except ImportError:
            return False
        model_dir = Path(
            self.config.get("model_dir", "~/.tts-cli/models/cosyvoice")
        ).expanduser()
        return model_dir.exists() and any(model_dir.iterdir())

    def warmup(self) -> None:
        _ = self.model
