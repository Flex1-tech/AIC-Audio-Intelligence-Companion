import logging
from typing import List, Callable, Optional
import threading
from core.state import app_state
from services.audio_validation_service import AudioValidationService
from services.library_service import LibraryService

logger = logging.getLogger("AIC.library")


class LibraryController:
    """
    Contrôleur gérant la bibliothèque musicale, l'importation de fichiers et dossiers, les filtres et les likes.
    """

    def __init__(
        self,
        validation_service: Optional[AudioValidationService] = None,
        library_service: Optional[LibraryService] = None,
    ):
        self.validation_service = validation_service or AudioValidationService()
        self.library_service = library_service or LibraryService(self.validation_service)

    def import_files_async(
        self,
        file_paths: List[str],
        on_complete: Optional[Callable[[int, int], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
    ) -> None:
        """
        Valide et importe des fichiers audio dans un thread séparé non-bloquant.
        """
        if not file_paths:
            return

        def _import() -> tuple[int, int]:
            valid_tracks, invalid_count = self.validation_service.validate_file_paths(file_paths)
            self._merge_tracks(valid_tracks)
            return len(valid_tracks), invalid_count

        def _log(valid_count: int, invalid_count: int) -> None:
            app_state.log_action(
                "IMPORT_FILES",
                f"{valid_count} morceaux importés ({invalid_count} ignorés)",
                {"imported": valid_count, "ignored": invalid_count},
            )

        self._run_import(_import, _log, "Validation des fichiers audio...", on_complete, on_error)

    def import_folder_async(
        self,
        folder_path: str,
        on_complete: Optional[Callable[[int, int], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
    ) -> None:
        """
        Scanne récursivement un dossier musical et importe ses fichiers audio de manière asynchrone.
        """
        if not folder_path:
            return

        def _import() -> tuple[int, int]:
            valid_tracks, invalid_count = self.library_service.process_folder_import(folder_path)
            self._merge_tracks(valid_tracks)
            if folder_path not in app_state.library.folder_paths:
                app_state.library.folder_paths.append(folder_path)
            return len(valid_tracks), invalid_count

        def _log(valid_count: int, _invalid_count: int) -> None:
            app_state.log_action(
                "IMPORT_FOLDER",
                f"Dossier importé : {folder_path} ({valid_count} morceaux trouvés)",
                {"folder": folder_path, "imported": valid_count},
            )

        self._run_import(_import, _log, f"Scanne du dossier {folder_path}...", on_complete, on_error)

    @staticmethod
    def _merge_tracks(valid_tracks) -> None:
        for track in valid_tracks:
            existing = app_state.library.tracks.setdefault(track.file_path, track)
            if existing.file_hash != track.file_hash:
                existing.file_hash = track.file_hash
                existing.file_size_bytes = track.file_size_bytes
                existing.in_database = False

    @staticmethod
    def _run_import(task, log_success, message: str, on_complete, on_error) -> None:
        app_state.is_processing = True
        app_state.processing_status_message = message
        app_state.notify()

        def _worker():
            counts, error = None, None
            try:
                counts = task()
            except Exception as e:
                logger.exception("Échec de l'import")
                error = str(e)

            # Dans tous les cas, sinon l'application resterait bloquée en « traitement en cours ».
            # log_action() notifie l'interface : une seule reconstruction de la liste.
            app_state.is_processing = False
            app_state.processing_status_message = "Prêt"
            if error is not None:
                app_state.log_action("IMPORT_ERROR", f"Échec de l'import : {error}")
                if on_error:
                    on_error(error)
                return
            log_success(*counts)
            if on_complete:
                on_complete(*counts)

        threading.Thread(target=_worker, daemon=True).start()

    def toggle_like(self, file_path: str) -> None:
        if file_path in app_state.library.tracks:
            track = app_state.library.tracks[file_path]
            track.is_liked = not track.is_liked
            app_state.log_action(
                "TOGGLE_LIKE",
                f"{'Liké' if track.is_liked else 'Unliké'} : {track.file_name}",
            )

    def remove_track(self, file_path: str) -> None:
        if file_path in app_state.library.tracks:
            track = app_state.library.tracks.pop(file_path)
            app_state.log_action("REMOVE_TRACK", f"Morceau retiré : {track.file_name}")

    def reset_library(self) -> None:
        app_state.library.clear()
        app_state.log_action("RESET_LIBRARY", "Bibliothèque réinitialisée")

    def set_search_query(self, query: str) -> None:
        app_state.session.search_query = query.strip()
        app_state.notify()

    def toggle_liked_filter(self) -> None:
        app_state.session.filter_liked_only = not app_state.session.filter_liked_only
        app_state.notify()

    def play_track(self, file_path: str) -> tuple[bool, str]:
        """Ouvre un morceau de la bibliothèque avec l'application par défaut."""
        from services.playback_service import PlaybackService

        return PlaybackService().play_track(file_path)

    def show_in_explorer(self, file_path: str) -> tuple[bool, str]:
        """Affiche et sélectionne le morceau dans l'Explorateur Windows."""
        from services.playback_service import PlaybackService

        return PlaybackService().show_in_explorer(file_path)

    def open_with_dialog(self, file_path: str) -> tuple[bool, str]:
        """Ouvre le dialogue 'Ouvrir avec…' pour ce morceau."""
        from services.playback_service import PlaybackService

        return PlaybackService().open_with_dialog(file_path)
