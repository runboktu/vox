import re


def split_text(text: str, max_length: int = 300) -> list[str]:
    sentences = re.split(r"([。！？!?；\n])", text)
    segments: list[str] = []
    current = ""

    for i, s in enumerate(sentences):
        current += s
        if i % 2 == 1 or len(current) >= max_length:
            stripped = current.strip()
            if stripped:
                segments.append(stripped)
            current = ""

    if current.strip():
        segments.append(current.strip())

    return segments


def clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[*#`_~]", "", text)
    return text.strip()
