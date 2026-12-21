"""Outils communs aux tests : médias de synthèse et voix générées simulées.

Les tests n'ont besoin que de FFmpeg (dans le PATH) : la synthèse vocale est
remplacée par un son dont la hauteur dépend du texte, ce qui permet de
distinguer les voix générées des voix fournies par l'utilisateur.
"""

import hashlib
import json
import os
import subprocess
from contextlib import contextmanager
from unittest import mock

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TTS_SECONDS = 0.6


def make_tone(path: str, seconds: float = 1.0, freq: int = 440) -> str:
    """Écrit un MP3 mono contenant une sinusoïde."""
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
         "-i", f"sine=frequency={freq}:duration={seconds}", "-ac", "1", path],
        check=True,
    )
    return path


def make_png(path: str, color=(200, 30, 30), size=(400, 300)) -> str:
    Image.new("RGB", size, color).save(path)
    return path


def duration(path: str) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "json", path], capture_output=True, text=True, check=True)
    return float(json.loads(out.stdout)["format"]["duration"])


def _fake_tts(text, output_path, model_name=None):
    freq = 300 + int(hashlib.sha1(text.encode()).hexdigest(), 16) % 600
    make_tone(output_path, TTS_SECONDS, freq)
    return True


@contextmanager
def fake_tts():
    """Remplace la synthèse vocale par un son court (TTS_SECONDS)."""
    with mock.patch("modules.pack_builder.synthesize_navigation_audio", _fake_tts):
        yield
