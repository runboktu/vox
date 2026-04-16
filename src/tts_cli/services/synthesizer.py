from pathlib import Path

from tts_cli.config import get_config
from tts_cli.engines.registry import get_engine, get_default_engine
from tts_cli.services.audio_io import convert_format
from tts_cli.utils.text import clean_text, split_text


class Synthesizer:
    def __init__(self, engine_name: str | None = None) -> None:
        config = get_config()
        name = engine_name or config.engine
        engine_config = config.engines.get(name, {})
        engine = get_engine(name, engine_config)
        self.fallback_warning: str | None = None

        if not engine.is_available():
            if engine_name is not None:
                # 用户显式指定了引擎，不可用时直接报错
                if name == "cosyvoice":
                    raise RuntimeError(
                        "CosyVoice 引擎不可用。请先运行: tts download cosyvoice\n"
                        "或使用 edge 引擎: tts speak ... --engine edge"
                    )
                raise RuntimeError(f"引擎 '{name}' 不可用，请检查依赖是否安装。")

            # 默认引擎不可用，自动 fallback 到 edge
            fallback_name = "edge"
            fallback_config = config.engines.get(fallback_name, {})
            fallback_engine = get_engine(fallback_name, fallback_config)
            if not fallback_engine.is_available():
                raise RuntimeError("没有可用的 TTS 引擎。请安装依赖或下载模型。")

            self.fallback_warning = (
                f"引擎 '{name}' 不可用，已自动切换到 '{fallback_name}'"
            )
            name = fallback_name
            engine = fallback_engine

        self.engine_name = name
        self.engine = engine
        self.config = config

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
        text = clean_text(text)
        segments = split_text(text)

        if len(segments) <= 1:
            result = self.engine.synthesize(
                text=text,
                output=output,
                voice=voice,
                ref_audio=ref_audio,
                ref_text=ref_text,
                speed=speed,
                language=language,
                stream=stream,
            )
        else:
            result = self._synthesize_multi_segment(
                segments, output, voice, ref_audio, ref_text, speed, language
            )

        post = self.config.postprocess
        if output.suffix.lstrip(".") != self.config.output_format:
            result = convert_format(
                result,
                output,
                format=self.config.output_format,
                sample_rate=post.sample_rate,
                normalize=post.normalize,
                target_db=post.target_db,
            )

        return result

    def _synthesize_multi_segment(
        self,
        segments: list[str],
        output: Path,
        voice: str | None,
        ref_audio: Path | None,
        ref_text: str | None,
        speed: float,
        language: str | None,
    ) -> Path:
        from pydub import AudioSegment

        combined = AudioSegment.empty()

        for i, segment in enumerate(segments):
            import tempfile

            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                segment_path = Path(f.name)

            self.engine.synthesize(
                text=segment,
                output=segment_path,
                voice=voice,
                ref_audio=ref_audio,
                ref_text=ref_text,
                speed=speed,
                language=language,
            )

            part = AudioSegment.from_file(str(segment_path))
            combined += part
            segment_path.unlink(missing_ok=True)

        combined.export(str(output), format=output.suffix.lstrip(".") or "wav")
        return output
