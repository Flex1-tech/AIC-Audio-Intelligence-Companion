"""
utils/audio_utils.py
--------------------
Utilitaires audio purs (sans dépendance GUI).

Extrait de func.py pour découpler les services Flet (audio_validation_service,
playlist_service) de customtkinter, qui n'est disponible que dans l'ancienne
interface CTK (interface.py / func.py).

Fonctions disponibles :
    - get_media_type(filepath)   → 'audio' | 'video' | None
    - is_audio_file(filepath)    → bool
    - is_valid_media(filepath)   → bool
    - run_ffprobe(cmd, timeout)  → subprocess.CompletedProcess
    - find_vlc()                 → str | None
"""

import logging
import os
import sys
import subprocess
import platform
from pathlib import Path
from shutil import which

import fleep

logger = logging.getLogger("AIC.audio")

# Rempli par tools/fetch_ffmpeg.py avant la construction de l'application.
HOMEBREW_PATH = "/opt/homebrew/bin:/usr/local/bin"
VENDORED_FFMPEG_DIR = Path(__file__).resolve().parent.parent / "vendor" / "ffmpeg" / "bin"

AUDIO_EXTENSIONS = {".mp3", ".m4a", ".aac", ".flac", ".wav", ".ogg", ".oga", ".opus", ".wma", ".aif", ".aiff"}


def get_media_type(filepath):
    """Retourne 'audio', 'video' ou None selon le contenu du fichier."""
    try:
        with open(filepath, "rb") as file:
            info = fleep.get(file.read(128))
        types = info.type
        if not types:
            return None
        if "audio" in types:
            return "audio"
        elif "video" in types:
            return "video"
        return None
    except Exception:
        return None


def is_audio_file(filepath):
    """
    Premier tri rapide avant ffprobe, qui reste seul juge de la validité du contenu.

    Une extension audio connue suffit : la signature des premiers octets rate des fichiers
    valides (MP3 sans étiquette ID3, certains M4A). fleep ne sert que pour les autres extensions.
    """
    if Path(filepath).suffix.lower() in AUDIO_EXTENSIONS:
        return True
    with open(filepath, "rb") as file:
        info = fleep.get(file.read(128))
    # Certains fichiers audio peuvent être classés comme vidéo
    return "audio" in info.type or "video" in info.type


class FFmpegMissingError(RuntimeError):
    """FFmpeg n'est ni livré avec l'application, ni installé sur le système."""

    def __init__(self):
        super().__init__("FFmpeg est introuvable. Réinstallez AIC, ou installez FFmpeg puis relancez l'application.")


def find_media_tool(name):
    """Retourne le chemin de 'ffmpeg' ou 'ffprobe' : version livrée avec AIC, sinon celle du système, sinon None."""
    bundled = VENDORED_FFMPEG_DIR / (f"{name}.exe" if sys.platform == "win32" else name)
    if bundled.is_file():
        if not os.access(bundled, os.X_OK):
            # Le droit d'exécution se perd quand l'application est empaquetée en zip.
            try:
                bundled.chmod(0o755)
            except OSError:
                return which(name)
        return str(bundled)
    found = which(name)
    if not found and sys.platform == "darwin":
        # Une application ouverte depuis le Finder ne reçoit pas le PATH du terminal.
        found = which(name, path=HOMEBREW_PATH)
    return found


def run_ffprobe(cmd, timeout=5):
    """Exécute une commande ffprobe et retourne le CompletedProcess."""
    kwargs = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "timeout": timeout,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    return subprocess.run(cmd, **kwargs)


def is_valid_media(filepath):
    """Retourne True si ffprobe valide le fichier comme média lisible contenant au moins un flux audio."""
    try:
        result = run_ffprobe(
            [
                find_media_tool("ffprobe") or "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=codec_type,sample_rate",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                filepath,
            ]
        )
        if result.returncode != 0:
            return False
        # Un fichier rempli de zéros est annoncé comme "mp3", mais avec une fréquence nulle.
        fields = result.stdout.lower().split()
        return fields[:1] == [b"audio"] and fields[1:2] != [b"0"]
    except Exception as e:
        logger.warning(f"Contenu non vérifié, fichier accepté : {filepath} ({type(e).__name__}: {e})")
        return True


def find_vlc():
    """
    Recherche l'exécutable VLC sur le système (PATH, emplacements courants).
    Retourne le chemin absolu ou None si introuvable.
    """
    vlc = which("vlc")
    if vlc:
        return vlc

    system = platform.system()

    if system == "Windows":
        possible_paths = []
        for drive in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            possible_paths.extend(
                [
                    Path(f"{drive}:/Program Files/VideoLAN/VLC/vlc.exe"),
                    Path(f"{drive}:/Program Files (x86)/VideoLAN/VLC/vlc.exe"),
                ]
            )
        for path in possible_paths:
            if path.exists():
                return str(path)

    elif system == "Linux":
        linux_paths = [
            Path("/usr/bin/vlc"),
            Path("/usr/local/bin/vlc"),
            Path("/snap/bin/vlc"),
            Path("/flatpak/exports/bin/org.videolan.VLC"),
        ]
        for path in linux_paths:
            if path.exists():
                return str(path)

    elif system == "Darwin":
        mac_paths = [
            Path("/Applications/VLC.app/Contents/MacOS/VLC"),
            Path("~/Applications/VLC.app/Contents/MacOS/VLC").expanduser(),
        ]
        for path in mac_paths:
            if path.exists():
                return str(path)

    return None
