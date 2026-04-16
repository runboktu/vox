from pathlib import Path


def convert_format(
    input_path: Path,
    output_path: Path,
    format: str = "wav",
    sample_rate: int = 24000,
    normalize: bool = True,
    target_db: float = -3.0,
) -> Path:
    from pydub import AudioSegment
    from pydub.effects import normalize as normalize_audio

    audio = AudioSegment.from_file(str(input_path))

    if audio.frame_rate != sample_rate:
        audio = audio.set_frame_rate(sample_rate)

    if normalize:
        audio = normalize_audio(audio)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    audio.export(str(output_path), format=format)

    return output_path


def get_audio_duration(path: Path) -> float:
    from pydub import AudioSegment

    audio = AudioSegment.from_file(str(path))
    return len(audio) / 1000.0


def validate_ref_audio(
    path: Path,
    min_seconds: float = 3.0,
    max_seconds: float = 60.0,
) -> None:
    if not path.exists():
        raise FileNotFoundError(f"音频文件不存在: {path}")

    duration = get_audio_duration(path)

    if duration < min_seconds:
        raise ValueError(f"参考音频过短: {duration:.1f}s，至少需要 {min_seconds}s")
    if duration > max_seconds:
        raise ValueError(f"参考音频过长: {duration:.1f}s，最多 {max_seconds}s")
