from enum import Enum


class AudioFormat(str, Enum):
    wav = "wav"
    mp3 = "mp3"
    flac = "flac"
    ogg = "ogg"
