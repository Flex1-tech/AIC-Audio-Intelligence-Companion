"""
utils/self_test.py
------------------
Autotest de l'application construite : analyse un son de synthèse avec le vrai FFmpeg,
le vrai modèle et une vraie base LanceDB temporaire, puis écrit un rapport JSON.

Lancé par tools/release.py quand AIC_SELF_TEST contient le chemin du rapport.
"""

from __future__ import annotations

import json
import os
import pathlib
import tempfile
import traceback
import wave

import numpy as np

from core.version import __version__


def _write_sound(path: pathlib.Path, seconds: int = 20, rate: int = 16000) -> None:
    t = np.arange(seconds * rate) / rate
    signal = 0.4 * np.sin(2 * np.pi * 220 * t) + 0.2 * np.sin(2 * np.pi * 3 * t) * np.sin(2 * np.pi * 880 * t)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((signal * 32767).astype("<i2").tobytes())


def run_self_test() -> dict:
    import extraction
    from utils.audio_utils import find_media_tool, is_valid_media

    report = {"ok": False, "version": __version__, "ffmpeg": find_media_tool("ffmpeg")}
    try:
        # LanceDB peut garder des fichiers ouverts sous Windows.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            sound = pathlib.Path(tmp) / "autotest.wav"
            _write_sound(sound)
            if not is_valid_media(str(sound)):
                raise RuntimeError("Le son de test est refusé à l'import")
            table = extraction.initialize_database(str(pathlib.Path(tmp) / "db"))
            vectors = extraction.process_files_batch({str(sound): True}, extraction.load_musicnn(), table)
            if len(vectors) != 1 or table.count_rows() != 1:
                raise RuntimeError("L'analyse du son de test n'a rien produit")
        report["ok"] = True
    except Exception:
        report["error"] = traceback.format_exc()
    return report


def run_and_exit(report_path: str) -> None:
    report = run_self_test()
    pathlib.Path(report_path).write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    os._exit(0 if report["ok"] else 1)
