import inspect
import logging
from pathlib import Path
from typing import Any, Callable, List, Optional

import flet as ft
from core.state import app_state
from ui.components.buttons import link_button, menu_items, primary_button, secondary_button
from ui.design_system.spacing import Radii, Spacing

logger = logging.getLogger("AIC.ui.result_dialog")

DIALOG_WIDTH = 540
ROW_HEIGHT = 40


async def _await_coroutine(coro: Any) -> Any:
    """Helper coroutine function pour exécuter et awaiter une coroutine déjà instanciée via page.run_task."""
    return await coro


class ResultDialog(ft.AlertDialog):
    """
    Annonce la playlist créée et montre ses morceaux.

    La playlist est déjà enregistrée. Les actions courantes sont visibles, les autres dans le menu « ⋮ ».
    """

    def __init__(
        self,
        count: int,
        file_name: str = "AIC Playlist.m3u8",
        file_path: str = "",
        folder_path: str = "",
        playlist_paths: Optional[List[str]] = None,
        window_height: Optional[float] = None,
        is_default_folder: bool = True,
        on_launch_vlc: Optional[Callable[[], Any]] = None,
        on_open_with: Optional[Callable[[], Any]] = None,
        on_open_folder: Optional[Callable[[str], Any]] = None,
        on_export_to: Optional[Callable[[], Any]] = None,
        on_set_as_default: Optional[Callable[[str], Any]] = None,
        on_regenerate: Optional[Callable[[], Any]] = None,
        on_close: Optional[Callable[[], Any]] = None,
        on_play_track: Optional[Callable[[str], Any]] = None,
        on_explore_track: Optional[Callable[[str], Any]] = None,
        on_change_folder: Optional[Callable[[], Any]] = None,  # Rétrocompatibilité
    ):
        self.count = count
        self.file_name = file_name
        self.file_path = file_path
        self.folder_path = folder_path
        self.playlist_paths = playlist_paths or []
        self._is_current_default = is_default_folder

        self._on_launch_vlc = on_launch_vlc
        self._on_open_with = on_open_with
        self._on_open_folder = on_open_folder
        self._on_export_to = on_export_to or on_change_folder
        self._on_set_as_default = on_set_as_default
        self._on_regenerate = on_regenerate
        self._on_close = on_close
        self._on_play_track = on_play_track
        self._on_explore_track = on_explore_track
        self._on_change_folder = on_change_folder

        # Calcul de la durée totale estimée
        total_duration_sec = 0.0
        for path in self.playlist_paths:
            if path in app_state.library.tracks:
                dur = app_state.library.tracks[path].duration_seconds
                if dur > 0:
                    total_duration_sec += dur
        if total_duration_sec <= 0:
            total_duration_sec = self.count * 210.0  # Estimation moyenne 3.5 min

        self._minutes = max(1, round(total_duration_sec / 60))

        self._summary_text = ft.Text(size=13, color=ft.Colors.ON_SURFACE_VARIANT)
        self._set_default_btn = link_button(
            "Toujours enregistrer dans ce dossier",
            icon=ft.Icons.BOOKMARK_BORDER_ROUNDED,
            on_click=self._handle_set_default,
        )
        self._refresh_location()

        # La liste prend la hauteur disponible : 30 morceaux ne tiennent jamais en entier.
        list_height = min(480, max(240, (window_height or 600) - 320), max(1, len(self.playlist_paths)) * ROW_HEIGHT)

        super().__init__(
            modal=True,
            title=ft.Column(
                [
                    ft.Text("Votre playlist est prête", size=20, weight=ft.FontWeight.BOLD),
                    self._summary_text,
                    self._set_default_btn,
                ],
                spacing=4,
                tight=True,
            ),
            content=ft.Container(
                content=self._build_tracks_view(),
                width=DIALOG_WIDTH,
                height=list_height,
                border=ft.Border.symmetric(vertical=ft.BorderSide(1, ft.Colors.OUTLINE)),
            ),
            actions=[
                ft.Row(
                    [
                        primary_button(
                            "Écouter",
                            icon=ft.Icons.PLAY_ARROW_ROUNDED,
                            tooltip="Lire la playlist avec VLC ou votre lecteur habituel",
                            on_click=self._handle_vlc,
                        ),
                        secondary_button("Ouvrir le dossier", on_click=self._handle_open_folder),
                        ft.PopupMenuButton(
                            icon=ft.Icons.MORE_VERT,
                            icon_color=ft.Colors.ON_SURFACE_VARIANT,
                            tooltip="Plus d'actions",
                            items=menu_items(
                                [
                                    ("Exporter ailleurs…", ft.Icons.DRIVE_FILE_MOVE_OUTLINED, self._handle_export_to),
                                    ("Ouvrir avec…", ft.Icons.OPEN_IN_NEW_ROUNDED, self._handle_open_with),
                                    ("Créer une autre playlist", ft.Icons.REFRESH_ROUNDED, self._handle_regenerate),
                                ]
                            ),
                        ),
                        ft.Container(expand=True),
                        link_button("Fermer", on_click=self._handle_close),
                    ],
                    spacing=10,
                    width=DIALOG_WIDTH,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
            ],
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            shape=ft.RoundedRectangleBorder(radius=Radii.LG),
            on_dismiss=self._handle_close,
        )

    def _refresh_location(self) -> None:
        folder = Path(self.folder_path)
        place = "/".join(folder.parts[-2:]) if len(folder.parts) > 2 else str(folder)
        self._summary_text.value = f"{self.count} morceaux, environ {self._minutes} min · Enregistrée dans {place}"
        self._summary_text.tooltip = self.file_path or self.folder_path
        self._set_default_btn.visible = not self._is_current_default

    def _build_tracks_view(self) -> ft.ListView:
        rows = []
        for number, path in enumerate(self.playlist_paths, 1):
            track = app_state.library.tracks.get(path)
            rows.append(
                ft.Row(
                    [
                        ft.Text(
                            str(number),
                            size=13,
                            width=28,
                            text_align=ft.TextAlign.RIGHT,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                        ft.Text(
                            track.title if track else Path(path).stem,
                            size=14,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                            expand=True,
                        ),
                        self._track_button(ft.Icons.PLAY_ARROW_ROUNDED, "Écouter", self._on_play_track, path),
                        self._track_button(
                            ft.Icons.FOLDER_OPEN, "Afficher dans le dossier", self._on_explore_track, path
                        ),
                    ],
                    spacing=Spacing.SM,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        return ft.ListView(controls=rows, item_extent=ROW_HEIGHT, padding=ft.Padding.only(right=Spacing.MD))

    def _track_button(self, icon, tooltip: str, callback, path: str) -> ft.IconButton:
        return ft.IconButton(
            icon=icon,
            icon_size=18,
            icon_color=ft.Colors.ON_SURFACE_VARIANT,
            tooltip=tooltip,
            on_click=lambda _e: self._safe_dispatch(callback, path),
        )

    def update_export_location(
        self,
        folder_path: str,
        file_path: str,
        file_name: str,
        is_default: bool = False,
    ) -> None:
        """Met à jour l'affichage en place après un export ponctuel réussi."""
        self.folder_path = folder_path
        self.file_path = file_path
        self.file_name = file_name
        self._is_current_default = is_default
        self._refresh_location()
        self._update_page()

    def mark_as_default(self) -> None:
        """Indique que l'emplacement actuel a été enregistré comme dossier par défaut."""
        self._is_current_default = True
        self._refresh_location()
        self._update_page()

    def _update_page(self) -> None:
        page = self._get_page()
        if page:
            page.update()

    def _get_page(self) -> Optional[Any]:
        """Retourne la page Flet si le contrôle y est attaché, sinon None sans lever RuntimeError."""
        try:
            return self.page
        except RuntimeError:
            return None

    # ── Dispatching asynchrone sécurisé des callbacks ─────────────────────────
    def _safe_dispatch(self, callback: Optional[Callable[..., Any]], *args, **kwargs) -> None:
        """Exécute un callback de manière sécurisée en respectant l'API Flet 0.86.4.

        Règle Flet 0.86.4 :
          page.run_task(handler, *args, **kwargs) exige que `handler` soit une coroutine
          function (inspect.iscoroutinefunction(handler) is True). On ne peut PAS lui
          passer directement une coroutine déjà créée ni une lambda synchrone.

        Stratégie :
          1. Si callback est async def (inspect.iscoroutinefunction) :
             On passe directement la fonction à page.run_task(callback, *args, **kwargs).
             Flet appellera la fonction et awaitera la coroutine sur son event loop sans TypeError.
          2. Si callback est synchrone (ou wrapper / lambda synchrone) :
             On appelle le callback : res = callback(*args, **kwargs).
             Si res est une coroutine (inspect.iscoroutine(res)) :
               On passe la coroutine à page.run_task(_await_coroutine, res).
               Comme `_await_coroutine` est une vraie coroutine function (async def),
               Flet l'accepte et await la coroutine sans aucune TypeError ni RuntimeWarning.
               Si la page Flet n'est pas disponible, on ferme la coroutine (res.close())
               pour garantir qu'aucun RuntimeWarning 'never awaited' n'est émis.
        """
        if not callback:
            return
        try:
            page = self._get_page()
            if inspect.iscoroutinefunction(callback):
                if page:
                    page.run_task(callback, *args, **kwargs)
                else:
                    logger.warning("Impossible de dispatcher la coroutine : page Flet non disponible.")
            else:
                res = callback(*args, **kwargs)
                if inspect.iscoroutine(res):
                    if page:
                        page.run_task(_await_coroutine, res)
                    else:
                        logger.warning("Impossible d'attendre la coroutine : page Flet non disponible.")
                        res.close()
        except Exception as err:
            logger.error(f"Erreur callback ResultDialog : {err}", exc_info=True)

    def _handle_close(self, _e=None) -> None:
        self._safe_dispatch(self._on_close)

    def _handle_vlc(self, _e=None) -> None:
        self._safe_dispatch(self._on_launch_vlc)

    def _handle_open_with(self, _e=None) -> None:
        self._safe_dispatch(self._on_open_with)

    def _handle_open_folder(self, _e=None) -> None:
        self._safe_dispatch(self._on_open_folder, self.folder_path)

    def _handle_export_to(self, _e=None) -> None:
        self._safe_dispatch(self._on_export_to)

    def _handle_set_default(self, _e=None) -> None:
        self._safe_dispatch(self._on_set_as_default, self.folder_path)

    def _handle_regenerate(self, _e=None) -> None:
        self._safe_dispatch(self._on_regenerate)


# Alias sémantique
RecommendationDiscoveryModal = ResultDialog
