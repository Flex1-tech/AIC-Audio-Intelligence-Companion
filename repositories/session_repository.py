from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, Optional

from core.state import AppState
from domain.track import Track
from utils.path_utils import get_user_data_dir

logger = logging.getLogger("AIC.session")

FORMAT_VERSION = 1


class SessionRepository:
    """
    Persistance JSON de la bibliothèque (morceaux, likes, dossiers) et des réglages.

    L'état est comparé à la dernière version écrite à intervalle régulier : toute modification
    est donc sauvegardée, quel que soit l'endroit du code qui l'a faite.
    """

    def __init__(self, state: AppState, path: Optional[Path] = None):
        self.state = state
        self.path = path or get_user_data_dir() / "library.json"
        self._last_saved: Optional[str] = None
        self._lock = threading.Lock()
        self._can_save = True
        self._thread: Optional[threading.Thread] = None

    # ── Chargement ──────────────────────────────────────────────────────────
    def load(self) -> None:
        """Restaure l'état sauvegardé. Ne lève jamais d'exception."""
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        except UnicodeDecodeError:
            self._set_aside()
            return
        except OSError as e:
            # Le fichier existe peut-être et est intact : ne surtout pas l'écraser.
            self._can_save = False
            logger.error(f"Sauvegarde illisible, enregistrement désactivé pour cette session : {e}")
            return

        try:
            data = json.loads(raw)
            tracks = {
                t["path"]: Track(
                    file_path=t["path"],
                    file_hash=t.get("hash"),
                    file_size_bytes=int(t.get("size", 0)),
                    is_liked=bool(t.get("liked", False)),
                )
                for t in data["tracks"]
            }
            folders = [str(f) for f in data.get("folders", [])]
            settings = dict(data.get("settings", {}))
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            logger.error(f"Sauvegarde corrompue : {e}")
            self._set_aside()
            return

        self.state.library.tracks = tracks
        self.state.library.folder_paths = folders
        self.state.session.restore(settings)
        self._last_saved = self._serialize()
        logger.info(f"Bibliothèque restaurée : {len(tracks)} morceau(x)")

    def _set_aside(self) -> None:
        """Met de côté un fichier corrompu au lieu de l'écraser."""
        backup = self.path.with_suffix(".corrompu.json")
        try:
            os.replace(self.path, backup)
            logger.error(f"Sauvegarde corrompue conservée dans {backup}")
        except OSError as e:
            self._can_save = False
            logger.error(f"Impossible de mettre de côté la sauvegarde corrompue : {e}")

    # ── Enregistrement ──────────────────────────────────────────────────────
    def _snapshot(self) -> Dict[str, Any]:
        # list() fige les collections, que d'autres threads peuvent modifier.
        return {
            "version": FORMAT_VERSION,
            "settings": self.state.session.to_dict(),
            "folders": list(self.state.library.folder_paths),
            "tracks": [
                {"path": t.file_path, "hash": t.file_hash, "size": t.file_size_bytes, "liked": t.is_liked}
                for t in list(self.state.library.tracks.values())
            ],
        }

    def _serialize(self) -> str:
        return json.dumps(self._snapshot(), ensure_ascii=False, indent=1)

    def save_if_changed(self) -> bool:
        """Écrit l'état s'il a changé. Retourne True si une écriture a eu lieu."""
        with self._lock:
            if not self._can_save:
                return False
            content = self._serialize()
            if content == self._last_saved:
                return False
            tmp = self.path.with_suffix(".tmp")
            try:
                # Écriture à côté puis remplacement atomique : un plantage ne corrompt pas la sauvegarde.
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(content)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, self.path)
            except (OSError, UnicodeError) as e:
                logger.error(f"Échec de la sauvegarde, nouvel essai au prochain passage : {e}")
                return False
            self._last_saved = content
            return True

    def start_autosave(self, interval: float = 1.0) -> None:
        """Lance la surveillance en arrière-plan et la sauvegarde finale à la fermeture."""
        if self._thread is not None:
            return
        import atexit

        stop = threading.Event()

        def _loop() -> None:
            while not stop.wait(interval):
                try:
                    self.save_if_changed()
                except Exception as e:
                    logger.error(f"Erreur de sauvegarde automatique : {e}")

        def _on_exit() -> None:
            stop.set()
            self.save_if_changed()

        self._thread = threading.Thread(target=_loop, daemon=True, name="aic-autosave")
        self._thread.start()
        atexit.register(_on_exit)
