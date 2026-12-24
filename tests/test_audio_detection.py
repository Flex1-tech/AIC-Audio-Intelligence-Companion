"""
tests/test_audio_detection.py
-----------------------------
Un fichier audio lisible ne doit pas être refusé à cause de ses premiers octets,
et un fichier inutilisable doit toujours l'être.
"""

import shutil
import subprocess

import pytest

from utils.audio_utils import is_audio_file, is_valid_media

needs_ffmpeg = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg est requis pour ce test"
)


def _accepted(path) -> bool:
    return is_audio_file(str(path)) and is_valid_media(str(path))


def _encode(path, *args):
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", "sine=duration=2", *args, str(path)]
    subprocess.run(cmd, check=True)


@pytest.mark.parametrize(
    "name, first_bytes",
    [
        ("sans_id3.mp3", b"\xff\xfb\x90\x64"),
        ("mpeg2.mp3", b"\xff\xf3\x40\xc4"),
        ("prefixe_zeros.MP3", b"\x00" * 64),
        ("dash.m4a", b"\x00\x00\x00\x18ftypdash"),
    ],
)
def test_known_extension_is_enough_for_first_check(tmp_path, name, first_bytes):
    f = tmp_path / name
    f.write_bytes(first_bytes + b"\x01" * 200)
    assert is_audio_file(str(f))


def test_unknown_extensions_still_checked_by_signature(tmp_path):
    text, tagged = tmp_path / "notes.txt", tmp_path / "piste.dat"
    text.write_bytes(b"bonjour" * 50)
    tagged.write_bytes(b"ID3\x03" + b"\x00" * 200)
    assert not is_audio_file(str(text))
    assert is_audio_file(str(tagged))


@needs_ffmpeg
@pytest.mark.parametrize("rate", ["44100", "22050"])
def test_mp3_without_id3_is_accepted(tmp_path, rate):
    f = tmp_path / "piste.mp3"
    _encode(f, "-ar", rate, "-id3v2_version", "0", "-write_xing", "0")
    assert f.read_bytes()[:3] != b"ID3"
    assert _accepted(f)


@needs_ffmpeg
@pytest.mark.parametrize(
    "content", [b"", b"\x00" * 300_000, b"<!DOCTYPE html><html></html>" * 50], ids=["vide", "zeros", "html"]
)
def test_unusable_mp3_is_rejected(tmp_path, content):
    f = tmp_path / "casse.mp3"
    f.write_bytes(content)
    assert not _accepted(f)
