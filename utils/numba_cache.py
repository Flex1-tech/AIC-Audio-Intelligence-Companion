"""
utils/numba_cache.py
--------------------
Cache des fonctions compilées par Numba (utilisées par librosa), partagé entre les lancements.

Un cache incohérent fait planter Python (segfault) à chaque analyse, sans exception à intercepter.
Cela arrive quand deux processus compilent en même temps dans le même dossier : Numba enregistre
chaque fonction et son enveloppe dans deux fichiers, qui peuvent alors venir de processus différents.

- Un seul processus utilise le cache partagé (verrou) ; les autres ont un cache temporaire.
- Un marqueur est posé pendant la première analyse. S'il est encore là au lancement suivant,
  l'analyse n'a pas abouti : le cache est vidé.
- Le dossier dépend des versions de l'application et des bibliothèques.
"""

import atexit
import hashlib
import importlib.metadata
import logging
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Optional

from core.version import __version__

logger = logging.getLogger("AIC.numba_cache")

_LIBRARIES = ("numba", "llvmlite", "numpy", "librosa")

_lock_file = None  # Garde le verrou jusqu'à la fin du processus
_marker: Optional[Path] = None  # None : rien à surveiller


def get_user_cache_dir() -> Path:
    """Dossier de cache de l'utilisateur pour AIC (Windows, macOS, Linux)."""
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    else:  # Linux / Unix
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return base / "AIC"


def _version_key() -> str:
    """Nom court (les chemins Windows sont limités) qui change avec l'application ou une bibliothèque."""
    versions = []
    for name in _LIBRARIES:
        try:
            versions.append(f"{name}={importlib.metadata.version(name)}")
        except importlib.metadata.PackageNotFoundError:
            versions.append(name)
    return f"{__version__}-{hashlib.sha256(' '.join(versions).encode()).hexdigest()[:8]}"


def _try_lock(path: Path):
    """Verrouille le fichier et le retourne, ou None s'il est pris. Le système le libère si le processus meurt."""
    file = open(path, "a+b")
    try:
        if os.name == "nt":
            import msvcrt

            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        file.close()
        return None
    return file


def _open_shared_cache() -> Optional[Path]:
    """Prend le cache partagé, vidé si la dernière analyse n'a pas abouti. None s'il est déjà utilisé."""
    global _lock_file, _marker
    root = get_user_cache_dir() / "numba_cache"
    key = _version_key()
    cache, marker = root / key, root / f"{key}.analyse-en-cours"
    root.mkdir(parents=True, exist_ok=True)

    lock = _try_lock(root / f"{key}.lock")
    if lock is None:
        return None
    try:
        if marker.exists():
            logger.warning("La dernière analyse n'a pas abouti : cache Numba vidé.")
            if cache.exists():
                shutil.rmtree(cache)
            marker.unlink()  # En dernier : un vidage incomplet sera repris au prochain lancement
        cache.mkdir(exist_ok=True)
    except OSError:
        lock.close()
        raise
    _lock_file, _marker = lock, marker
    return cache


def configure_numba_cache() -> None:
    """Choisit le dossier de cache. À appeler au démarrage, avant tout import de Numba."""
    if os.environ.get("NUMBA_CACHE_DIR"):
        return  # Dossier choisi par l'utilisateur : ne jamais le vider
    try:
        cache = _open_shared_cache()
    except OSError as e:
        logger.warning(f"Cache Numba partagé inutilisable : {e}")
        cache = None
    if cache is None:
        try:
            cache = Path(tempfile.mkdtemp(prefix="aic-numba-"))
        except OSError:
            return  # Numba utilisera son répertoire par défaut
        atexit.register(shutil.rmtree, cache, ignore_errors=True)
        logger.info("Cache Numba temporaire utilisé pour cette session.")
    os.environ["NUMBA_CACHE_DIR"] = str(cache)


def mark_analysis_started() -> None:
    """À appeler juste avant d'utiliser librosa. Sans effet après une première analyse réussie."""
    if _marker:
        try:
            _marker.touch()
        except OSError as e:
            logger.warning(f"Marqueur d'analyse non écrit : {e}")


def mark_analysis_succeeded() -> None:
    """Le cache a servi sans planter : il sera réutilisé au prochain lancement."""
    global _marker
    if _marker:
        try:
            _marker.unlink(missing_ok=True)
            _marker = None
        except OSError as e:
            logger.warning(f"Marqueur d'analyse non retiré : {e}")
