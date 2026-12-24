import os
import pathlib
import sys
import threading

import flet as ft

from core.state import app_state
from controllers.library_controller import LibraryController
from controllers.recommendation_controller import RecommendationController
from domain.session import MIN_WINDOW_HEIGHT, MIN_WINDOW_WIDTH
from repositories.session_repository import SessionRepository
from services.ai_engine_service import AIEngineService
from services.database_service import DatabaseService
from ui.components.result_dialog import ResultDialog
from ui.components.splash_screen import SplashScreen
from ui.design_system import get_dark_theme, get_light_theme
from ui.design_system.colors import ObsidianColors
from ui.views.main_layout import MainLayout
from utils.path_utils import setup_logging, get_asset_path, write_crash_log, open_folder

# Initialisation du logger applicatif centralisé
logger = setup_logging()

# ── Configuration du cache Numba cross-plateforme (Windows, macOS, Linux) ──────
if os.name == "nt":
    _base_cache = pathlib.Path(os.environ.get("LOCALAPPDATA") or pathlib.Path.home() / "AppData" / "Local")
elif sys.platform == "darwin":
    _base_cache = pathlib.Path.home() / "Library" / "Caches"
else:  # Linux / Unix
    _xdg_cache = os.environ.get("XDG_CACHE_HOME")
    _base_cache = pathlib.Path(_xdg_cache) if _xdg_cache else pathlib.Path.home() / ".cache"

_aic_numba_cache = _base_cache / "AIC" / "numba_cache"
try:
    _aic_numba_cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("NUMBA_CACHE_DIR", str(_aic_numba_cache))
except Exception:
    pass  # Fallback silencieux : Numba utilisera le répertoire par défaut


_session_repository = None


def _restore_session_once() -> None:
    """Recharge la bibliothèque et active la sauvegarde automatique, une seule fois par processus."""
    global _session_repository
    # Les captures d'écran et l'autotest ne doivent ni montrer ni modifier la vraie bibliothèque.
    if _session_repository is not None or os.environ.get("AIC_CAPTURE_MODE") == "1" or os.environ.get("AIC_SELF_TEST"):
        return
    _session_repository = SessionRepository(app_state)
    _session_repository.load()
    _session_repository.start_autosave()


def _handle_uncaught_exception(exc_type, exc_value, exc_traceback):
    """Hook enrichi : log via le logger ET via write_crash_log."""
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    # Écriture systématique dans aic_crash.log (%APPDATA%/AIC/logs/aic_crash.log, CWD, Home)
    write_crash_log(exc_type, exc_value, exc_traceback, origin="UNCAUGHT_MAIN_PROCESS")
    # Écriture dans aic.log (logger applicatif)
    logger.critical("Uncaught exception in main process:", exc_info=(exc_type, exc_value, exc_traceback))


sys.excepthook = _handle_uncaught_exception


def _handle_thread_exception(args):
    write_crash_log(args.exc_type, args.exc_value, args.exc_traceback, origin="UNCAUGHT_THREAD_EXCEPTION")
    logger.error(
        "Uncaught exception in background thread:", exc_info=(args.exc_type, args.exc_value, args.exc_traceback)
    )


threading.excepthook = _handle_thread_exception


def main(page: ft.Page) -> None:
    """Initialise la page Flet, les services et les événements UI."""
    try:
        _restore_session_once()

        page.title = "AIC — Audio Intelligence Companion"
        page.bgcolor = ObsidianColors.BG_DARK  # Dark background during splash
        page.theme_mode = ft.ThemeMode.DARK

        font_bold = get_asset_path("fonts/CinzelDecorative-Bold.ttf")
        font_regular = get_asset_path("fonts/CinzelDecorative-Regular.ttf")
        fonts_dict = {}
        is_web = getattr(page, "web", False) or bool(os.environ.get("FLET_FORCE_WEB_SERVER"))
        if font_bold and font_bold.exists():
            fonts_dict["Cinzel Decorative Bold"] = "/fonts/CinzelDecorative-Bold.ttf" if is_web else str(font_bold)
        if font_regular and font_regular.exists():
            fonts_dict["Cinzel Decorative Regular"] = (
                "/fonts/CinzelDecorative-Regular.ttf" if is_web else str(font_regular)
            )
        if fonts_dict:
            page.fonts = fonts_dict

        icon_path = get_asset_path("icon.ico") or get_asset_path("icon.png")
        if icon_path and icon_path.exists():
            try:
                page.window.icon = str(icon_path)
            except Exception as e:
                logger.warning(f"Impossible de définir l'icône de fenêtre : {e}")

        page.theme = get_light_theme()
        page.dark_theme = get_dark_theme()
        page.window.min_width = MIN_WINDOW_WIDTH
        page.window.min_height = MIN_WINDOW_HEIGHT

        def handle_window_event(e) -> None:
            if e.type == ft.WindowEventType.RESIZED and not page.window.maximized and not page.window.full_screen:
                width, height = int(page.window.width or 0), int(page.window.height or 0)
                if width >= MIN_WINDOW_WIDTH and height >= MIN_WINDOW_HEIGHT:
                    app_state.session.window_width = width
                    app_state.session.window_height = height

        page.window.on_event = handle_window_event
        page.padding = 0

        ai_service = AIEngineService()
        db_service = DatabaseService()
        library_controller = LibraryController()
        rec_controller = RecommendationController()

        file_picker = ft.FilePicker()
        page.services.append(file_picker)

        def _show_toast(message: str, is_error: bool = False, duration: int = 4000) -> None:
            """Affiche une notification toast dismissible (croix × uniquement) sur le thread UI."""
            snack = ft.SnackBar(
                content=ft.Text(
                    message,
                    color=ObsidianColors.TEXT_WHITE if is_error else ObsidianColors.BG_DARK,
                ),
                bgcolor=ObsidianColors.ERROR_BG if is_error else ObsidianColors.PRIMARY,
                duration=duration,
                show_close_icon=True,
                close_icon_color=ObsidianColors.TEXT_WHITE if is_error else ObsidianColors.BG_DARK,
            )
            page.overlay.clear()
            page.overlay.append(snack)
            snack.open = True
            try:
                page.update()
            except Exception:
                pass

        def on_import_error(err: str) -> None:
            async def _show_import_error() -> None:
                layout.library_view.set_loading(False)
                _show_toast(f"Échec de l'import : {err[:120]}", is_error=True, duration=6000)

            page.run_task(_show_import_error)

        async def handle_pick_files() -> None:
            if app_state.is_processing:
                _show_toast("Un traitement ou un import est déjà en cours. Veuillez patienter.", is_error=False)
                return
            layout.library_view.set_loading(True)
            files = await file_picker.pick_files(
                allow_multiple=True,
                dialog_title="Sélectionner des fichiers audio pour AIC",
            )
            if not files:
                layout.library_view.set_loading(False)
                return

            file_paths = [f.path for f in files if f.path]
            if not file_paths:
                layout.library_view.set_loading(False)
                return

            _show_toast(f"Importation de {len(file_paths)} fichier(s)…")

            def on_complete_files(valid_count: int, invalid_count: int) -> None:
                async def _finish() -> None:
                    app_state.session.filter_liked_only = False
                    app_state.session.search_query = ""
                    layout.library_view.search_entry.value = ""
                    layout.library_view.filter_chip.selected = False
                    layout.library_view.set_loading(False)
                    _show_toast(f"{valid_count} morceau(x) ajouté(s) ({invalid_count} ignoré(s))")
                    app_state.notify()

                page.run_task(_finish)

            library_controller.import_files_async(file_paths, on_complete=on_complete_files, on_error=on_import_error)

        async def handle_pick_folder() -> None:
            if app_state.is_processing:
                _show_toast("Un traitement ou un import est déjà en cours. Veuillez patienter.", is_error=False)
                return
            layout.library_view.set_loading(True)
            folder_path = await file_picker.get_directory_path(
                dialog_title="Sélectionner un dossier musical pour AIC",
            )
            if not folder_path:
                layout.library_view.set_loading(False)
                return

            _show_toast(f"Balayage du dossier : {folder_path}…")

            def on_complete_folder(valid_count: int, invalid_count: int) -> None:
                async def _finish() -> None:
                    app_state.session.filter_liked_only = False
                    app_state.session.search_query = ""
                    layout.library_view.search_entry.value = ""
                    layout.library_view.filter_chip.selected = False
                    layout.library_view.set_loading(False)
                    _show_toast(f"{valid_count} morceau(x) indexé(s) depuis le dossier ({invalid_count} ignoré(s))")
                    app_state.notify()

                page.run_task(_finish)

            library_controller.import_folder_async(
                folder_path, on_complete=on_complete_folder, on_error=on_import_error
            )

        def handle_like_track(file_path: str) -> None:
            if app_state.is_processing:
                _show_toast("Impossible de modifier les likes pendant un traitement.", is_error=False)
                return
            library_controller.toggle_like(file_path)

        def handle_delete_track(file_path: str) -> None:
            if app_state.is_processing:
                _show_toast("Impossible de supprimer un morceau pendant un traitement.", is_error=False)
                return
            library_controller.remove_track(file_path)

        def handle_play_track(file_path: str) -> None:
            success, msg = library_controller.play_track(file_path)
            if not success:
                _show_toast(msg, is_error=True)

        def handle_explore_track(file_path: str) -> None:
            success, msg = library_controller.show_in_explorer(file_path)
            if not success:
                _show_toast(msg, is_error=True)

        def handle_search(query: str) -> None:
            library_controller.set_search_query(query)

        def handle_reset() -> None:
            if app_state.is_processing:
                _show_toast("Impossible de réinitialiser la bibliothèque pendant un traitement.", is_error=False)
                return
            if app_state.library.total_tracks_count == 0:
                _show_toast("La bibliothèque est déjà vide.", is_error=False)
                return

            def _confirm(_e) -> None:
                page.pop_dialog()
                library_controller.reset_library()
                _show_toast("Bibliothèque réinitialisée.")

            page.show_dialog(
                ft.AlertDialog(
                    modal=True,
                    title=ft.Text("Réinitialiser la bibliothèque ?"),
                    content=ft.Text(
                        f"{app_state.library.total_tracks_count} morceau(x) et "
                        f"{app_state.library.liked_tracks_count} like(s) seront retirés d'AIC. "
                        "Cette action est irréversible. Vos fichiers audio ne sont pas supprimés."
                    ),
                    actions=[
                        ft.TextButton(content="Annuler", on_click=lambda _e: page.pop_dialog()),
                        ft.FilledButton(
                            content="Réinitialiser",
                            style=ft.ButtonStyle(bgcolor=ObsidianColors.ERROR_BG, color=ObsidianColors.TEXT_WHITE),
                            on_click=_confirm,
                        ),
                    ],
                )
            )

        def handle_theme_toggle(_e) -> None:
            is_dark = page.theme_mode == ft.ThemeMode.DARK or (
                page.theme_mode == ft.ThemeMode.SYSTEM and page.platform_brightness == ft.Brightness.DARK
            )
            new_mode = ft.ThemeMode.LIGHT if is_dark else ft.ThemeMode.DARK
            page.theme_mode = new_mode
            page.bgcolor = ft.Colors.SURFACE
            app_state.session.theme_mode = "light" if new_mode == ft.ThemeMode.LIGHT else "dark"
            page.update()

        async def handle_pick_export_folder() -> None:
            folder_path = await file_picker.get_directory_path(
                dialog_title="Sélectionner le dossier d'exportation des playlists",
            )
            if folder_path:
                app_state.session.export_folder_path = folder_path
                layout.settings_view.update_export_folder(folder_path)
                _show_toast(f"Dossier d'exportation mis à jour : {folder_path}")

        dialog = None  # Référence au modal actif (nécessaire pour update_export_location)

        def handle_start_recommendation() -> None:
            if app_state.is_processing:
                _show_toast("Un calcul de recommandation est déjà en cours. Veuillez patienter.", is_error=False)
                return
            total_count = app_state.library.total_tracks_count
            liked_count = app_state.library.liked_tracks_count
            if total_count == 0:
                _show_toast(
                    "Aucune chanson dans la bibliothèque. Importez des fichiers audio pour commencer.",
                    is_error=False,
                    duration=5000,
                )
                return
            if not app_state.library.is_recommendation_ready:
                if liked_count == 0:
                    _show_toast(
                        "Aucune chanson likée. Likez au moins 3 chansons pour générer une playlist.",
                        is_error=False,
                        duration=5000,
                    )
                else:
                    remaining = max(0, 3 - liked_count)
                    _show_toast(
                        f"Vous avez {liked_count}/3 morceau(x) liké(s). Likez encore {remaining} morceau(x) pour générer la playlist.",
                        is_error=False,
                        duration=5000,
                    )
                return

            def on_success(export_res) -> None:
                async def _open_modal() -> None:
                    # ── Helpers synchrones sûrs ───────────────────────────────────────────

                    def _do_open_folder(folder: str) -> None:
                        success = open_folder(folder)
                        if not success:
                            _show_toast("Impossible d'ouvrir le dossier de destination.", is_error=True)

                    async def _do_export_to() -> None:
                        """Export ponctuel vers un dossier choisi par l'utilisateur.
                        Ne modifie pas le dossier d'export par défaut persistant.
                        """
                        new_dir = await file_picker.get_directory_path(
                            dialog_title="Exporter vers… (dossier de destination ponctuel)"
                        )
                        if not new_dir:
                            return
                        result = rec_controller.export_playlist(
                            export_res.playlist_paths,
                            custom_folder=new_dir,
                            persist_as_default=False,
                        )
                        if result.success:
                            is_default = new_dir == app_state.session.export_folder_path
                            dialog.update_export_location(
                                folder_path=result.folder_path,
                                file_path=result.file_path,
                                file_name=result.file_name,
                                is_default=is_default,
                            )
                            _show_toast(f"Playlist exportée dans : {result.folder_path}")
                        else:
                            _show_toast(result.message, is_error=True)

                    def _do_set_as_default(folder: str) -> None:
                        """Mémorise le dossier actuel comme dossier d'export par défaut."""
                        rec_controller.set_default_export_folder(folder)
                        layout.settings_view.update_export_folder(folder)
                        dialog.mark_as_default()
                        _show_toast(f"Dossier par défaut mis à jour : {folder}")

                    def _do_regenerate() -> None:
                        page.pop_dialog()
                        handle_start_recommendation()

                    async def _do_change_library() -> None:
                        """Ferme le modal et ouvre le sélecteur de bibliothèque musicale source."""
                        page.pop_dialog()
                        await handle_pick_folder()

                    # Détermine si l'export est dans le dossier par défaut persistant
                    is_default = (
                        export_res.folder_path == app_state.session.export_folder_path
                        or not app_state.session.export_folder_path
                    )

                    nonlocal dialog
                    dialog = ResultDialog(
                        count=export_res.track_count,
                        file_name=export_res.file_name,
                        file_path=export_res.file_path,
                        folder_path=export_res.folder_path,
                        playlist_paths=export_res.playlist_paths,
                        lambda_mmr=app_state.session.lambda_mmr,
                        is_default_folder=is_default,
                        on_launch_vlc=_launch_vlc,
                        on_open_with=_open_with_playlist,
                        on_open_folder=_do_open_folder,
                        on_export_to=_do_export_to,
                        on_set_as_default=_do_set_as_default,
                        on_regenerate=_do_regenerate,
                        on_change_library=_do_change_library,
                        on_close=lambda: page.pop_dialog(),
                        on_play_track=_play_playlist_track,
                        on_explore_track=_explore_playlist_track,
                    )
                    page.show_dialog(dialog)

                page.run_task(_open_modal)

            def on_error(err: str) -> None:
                # Traduit les erreurs techniques en messages utilisateur intelligibles
                user_msg = err
                if "no locator available" in err or "cannot cache function" in err:
                    user_msg = "Erreur de configuration du cache audio. Redémarrez l'application."
                elif "FileNotFoundError" in err:
                    user_msg = "Fichier audio introuvable ou format non supporté."
                elif "OutOfMemoryError" in err or "MemoryError" in err:
                    user_msg = "Mémoire insuffisante pour traiter les fichiers. Réduisez le nombre de morceaux."
                elif len(err) > 120:
                    # Tronquer les messages techniques trop longs
                    user_msg = err[:120] + "…"

                async def _show_err() -> None:
                    _show_toast(f"Erreur recommandation : {user_msg}", is_error=True, duration=6000)

                page.run_task(_show_err)

            def on_progress(_done: int, _total: int) -> None:
                async def _show_progress() -> None:
                    layout.action_bar.update_progress()

                page.run_task(_show_progress)

            def on_cancelled(analyzed: int) -> None:
                async def _show_cancelled() -> None:
                    kept = f" {analyzed} morceau(x) analysé(s) et conservé(s)." if analyzed else ""
                    _show_toast(f"Analyse arrêtée.{kept}")

                page.run_task(_show_cancelled)

            rec_controller.run_recommendation_async(
                on_success=on_success, on_error=on_error, on_progress=on_progress, on_cancelled=on_cancelled
            )

        def _launch_vlc() -> None:
            if not app_state.session.last_generated_playlist_path:
                _show_toast(
                    "Aucune playlist n'a encore été générée. Cliquez d'abord sur 'Générer la Playlist IA'.",
                    is_error=False,
                )
                return
            success, msg = rec_controller.launch_vlc()
            _show_toast(msg, is_error=not success)

        def _open_with_playlist() -> None:
            if not app_state.session.last_generated_playlist_path:
                return
            success, msg = rec_controller.open_playlist_with_dialog()
            if not success:
                _show_toast(msg, is_error=True)

        def _play_playlist_track(file_path: str) -> None:
            success, msg = rec_controller.play_track(file_path)
            if not success:
                _show_toast(msg, is_error=True)

        def _explore_playlist_track(file_path: str) -> None:
            success, msg = rec_controller.show_track_in_explorer(file_path)
            if not success:
                _show_toast(msg, is_error=True)

        layout = MainLayout(
            on_pick_files=handle_pick_files,
            on_pick_folder=handle_pick_folder,
            on_like_track=handle_like_track,
            on_delete_track=handle_delete_track,
            on_search=handle_search,
            on_start_recommendation=handle_start_recommendation,
            on_reset=handle_reset,
            on_cancel=rec_controller.cancel_recommendation,
            on_theme_toggle=handle_theme_toggle,
            on_pick_export_folder=handle_pick_export_folder,
            on_play_track=handle_play_track,
            on_explore_track=handle_explore_track,
        )

        splash_active = True

        def on_state_change() -> None:
            try:
                if not splash_active:
                    layout.update_all()
                    page.update()
            except Exception:
                logger.exception("Échec de la mise à jour de l'interface")

        app_state.subscribe(on_state_change)

        # ── Intégration du Splash Screen & Main Layout ────────────────────────
        def finish_splash() -> None:
            nonlocal splash_active
            logger.info("SPLASH: FINISH")
            try:
                splash_active = False
                if splash_screen in root_stack.controls:
                    root_stack.controls.remove(splash_screen)
                    logger.info("SPLASH: REMOVED")
                page.theme_mode = ft.ThemeMode(app_state.session.theme_mode)
                page.bgcolor = ft.Colors.SURFACE
                root_stack.update()
                layout.update_all()
                page.update()
                if os.environ.get("AIC_SELF_TEST"):
                    from utils.self_test import run_and_exit

                    threading.Thread(target=run_and_exit, args=(os.environ["AIC_SELF_TEST"],), daemon=True).start()
                # Signal MAIN_UI_READY via fichier d'état (AIC_CAPTURE_MODE=1 uniquement)
                if os.environ.get("AIC_CAPTURE_MODE") == "1":
                    _state_file = os.environ.get("AIC_STATE_FILE", "")
                    if _state_file:
                        try:
                            import time as _t

                            pathlib.Path(_state_file).write_text(
                                f"MAIN_UI_READY|{int(_t.time() * 1000)}", encoding="utf-8"
                            )
                        except Exception:
                            pass
            except Exception as e:
                logger.error(f"Erreur lors du retrait du Splash Screen : {e}", exc_info=True)

        splash_screen = SplashScreen(page=page, on_complete=finish_splash)

        root_stack = ft.Stack(
            [
                layout,
                splash_screen,
            ],
            expand=True,
        )

        page.add(root_stack)
        logger.info("SPLASH: ATTACHED")

        # ── Signal de synchronisation Capture (AIC_CAPTURE_MODE=1 uniquement) ──
        if os.environ.get("AIC_CAPTURE_MODE") == "1":
            _state_file = os.environ.get("AIC_STATE_FILE", "")
            if _state_file:
                try:
                    import time as _t

                    pathlib.Path(_state_file).write_text(f"INIT|{int(_t.time() * 1000)}", encoding="utf-8")
                    logger.info("[CAPTURE MODE] AIC_STATE_FILE initialisé (state=INIT)")
                except Exception as e:
                    logger.debug(f"[CAPTURE MODE] Impossible d'écrire AIC_STATE_FILE : {e}")

        async def run_splash_task() -> None:
            try:
                try:
                    if page.window:
                        await page.window.to_front()
                        # Au démarrage, la fenêtre envoie sa taille par défaut et écraserait la nôtre :
                        # on ne l'applique donc qu'une fois la fenêtre prête.
                        page.window.width = app_state.session.window_width
                        page.window.height = app_state.session.window_height
                        page.update()
                except Exception as focus_err:
                    logger.debug(f"window.to_front() non disponible sur cette plateforme : {focus_err}")
                await splash_screen.start_animation_async()
            except Exception as splash_err:
                write_crash_log(type(splash_err), splash_err, splash_err.__traceback__, origin="SPLASH_ANIMATION_ERROR")
                logger.error(f"Erreur animation Splash Screen : {splash_err}", exc_info=True)
                finish_splash()

        page.run_task(run_splash_task)

        def preload_background() -> None:
            try:
                logger.info("Préchargement des ressources IA et base de données en arrière-plan...")
                ai_service.preload_resources()
                db_service.initialize_db()
                app_state.notify()
                logger.info("Préchargement des ressources terminé avec succès.")
            except Exception as e:
                write_crash_log(type(e), e, e.__traceback__, origin="PRELOAD_BACKGROUND_ERROR")
                logger.error(f"Erreur lors du préchargement en arrière-plan : {e}", exc_info=True)

        threading.Thread(target=preload_background, daemon=True).start()

    except Exception as fatal_err:
        log_file_path = write_crash_log(
            type(fatal_err), fatal_err, fatal_err.__traceback__, origin="FATAL_STARTUP_ERROR"
        )
        logger.critical("Erreur fatale au démarrage d'AIC:", exc_info=True)
        try:
            page.clean()
            page.add(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Icon(ft.Icons.ERROR_OUTLINED, color=ObsidianColors.ERROR, size=48),
                            ft.Text(
                                "Erreur lors du démarrage d'AIC",
                                size=20,
                                weight=ft.FontWeight.BOLD,
                                color=ObsidianColors.TEXT_PRIMARY,
                            ),
                            ft.Text(
                                f"Détails de l'erreur : {fatal_err}",
                                size=13,
                                color=ObsidianColors.TEXT_SECONDARY,
                            ),
                            ft.Text(
                                f"Le journal détaillé a été enregistré dans :\n{log_file_path}",
                                size=12,
                                color=ObsidianColors.TEXT_MUTED,
                                font_family="monospace",
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
                    ),
                    alignment=ft.Alignment.CENTER,
                    padding=30,
                    expand=True,
                )
            )
        except Exception:
            pass


if __name__ == "__main__":
    try:
        ft.run(main)
    except Exception as main_run_err:
        write_crash_log(type(main_run_err), main_run_err, main_run_err.__traceback__, origin="FT_RUN_MAIN_ERROR")
        sys.exit(1)
