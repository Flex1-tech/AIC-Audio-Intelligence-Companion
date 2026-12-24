import inspect
import logging
from pathlib import Path
from typing import Any, Callable, List, Optional

import flet as ft
from core.state import app_state
from ui.components.buttons import link_button, primary_button, secondary_button
from ui.design_system.spacing import Radii, Spacing

logger = logging.getLogger("AIC.ui.result_dialog")


async def _await_coroutine(coro: Any) -> Any:
    """Helper coroutine function pour exécuter et awaiter une coroutine déjà instanciée via page.run_task."""
    return await coro


class ResultDialog(ft.AlertDialog):
    """
    Modal de découverte post-recommandation Obsidian Horizon.

    Hiérarchie UX stricte :
    1. Célébration & Statut (Playlist générée et automatiquement exportée)
    2. Hero Action : « Écouter avec VLC »
    3. Cartouche d'Export Actuel :
       - Chemin d'export clair et concis
       - « Ouvrir le dossier » (accès rapide direct)
       - « Exporter vers… » (export ponctuel vers une autre destination)
       - (Optionnel) « Définir comme dossier par défaut »
    4. Volet dépliable des morceaux recommandés avec scores MMR
    5. Footer discret :
       - « Régénérer »
       - « Changer de bibliothèque »
       - « Fermer »
    """

    def __init__(
        self,
        count: int,
        file_name: str = "AIC Playlist.m3u8",
        file_path: str = "",
        folder_path: str = "",
        playlist_paths: Optional[List[str]] = None,
        lambda_mmr: float = 0.7,
        is_default_folder: bool = True,
        on_launch_vlc: Optional[Callable[[], Any]] = None,
        on_open_with: Optional[Callable[[], Any]] = None,
        on_open_folder: Optional[Callable[[str], Any]] = None,
        on_export_to: Optional[Callable[[], Any]] = None,
        on_set_as_default: Optional[Callable[[str], Any]] = None,
        on_regenerate: Optional[Callable[[], Any]] = None,
        on_change_library: Optional[Callable[[], Any]] = None,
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
        self.lambda_mmr = lambda_mmr
        self._is_current_default = is_default_folder

        self._on_launch_vlc = on_launch_vlc
        self._on_open_with = on_open_with
        self._on_open_folder = on_open_folder
        self._on_export_to = on_export_to or on_change_folder
        self._on_set_as_default = on_set_as_default
        self._on_regenerate = on_regenerate
        self._on_change_library = on_change_library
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

        estimated_minutes = max(1, round(total_duration_sec / 60))

        # ── Composants d'état réactifs ──────────────────────────────────────────
        self._export_status_text = ft.Text(
            "Exportée automatiquement dans :" if self._is_current_default else "Exportée dans :",
            size=12,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )

        self._export_path_text = ft.Text(
            self._format_display_path(self.folder_path, self.file_name),
            size=12,
            weight=ft.FontWeight.W_500,
            font_family="monospace",
            color=ft.Colors.ON_SURFACE,
            overflow=ft.TextOverflow.ELLIPSIS,
            tooltip=self.file_path or self.folder_path,
        )

        self._set_default_btn = link_button(
            "Définir comme dossier par défaut",
            icon=ft.Icons.BOOKMARK_BORDER_ROUNDED,
            visible=not self._is_current_default,
            on_click=self._handle_set_default,
        )

        # Volet déroulant des pistes recommandées
        self._tracks_list_view = self._build_tracks_view()
        self._tracks_container = ft.Container(
            content=self._tracks_list_view,
            visible=False,
            height=160,
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            border_radius=Radii.SM,
            padding=Spacing.SM,
            border=ft.Border.all(1, ft.Colors.OUTLINE),
        )

        self._toggle_tracks_icon = ft.Icon(
            ft.Icons.KEYBOARD_ARROW_DOWN_ROUNDED,
            size=18,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )

        # ── Construction de la modale ─────────────────────────────────────────
        super().__init__(
            modal=True,
            content=ft.Container(
                width=520,
                content=ft.Column(
                    [
                        # 1. En-tête : Célébration & Statut
                        ft.Row(
                            [
                                ft.Container(
                                    content=ft.Icon(
                                        ft.Icons.CHECK_CIRCLE_ROUNDED,
                                        color=ft.Colors.TERTIARY,
                                        size=22,
                                    ),
                                    bgcolor=ft.Colors.TERTIARY_CONTAINER,
                                    padding=6,
                                    border_radius=Radii.FULL,
                                ),
                                ft.Column(
                                    [
                                        ft.Text(
                                            "Votre playlist est prête",
                                            size=17,
                                            weight=ft.FontWeight.BOLD,
                                            color=ft.Colors.ON_SURFACE,
                                        ),
                                        ft.Text(
                                            f"{self.count} morceaux recommandés  •  ~{estimated_minutes} min",
                                            size=12,
                                            color=ft.Colors.ON_SURFACE_VARIANT,
                                        ),
                                    ],
                                    spacing=2,
                                    expand=True,
                                ),
                                ft.Container(
                                    content=ft.Text(
                                        f"MMR λ={self.lambda_mmr:.1f}",
                                        size=11,
                                        weight=ft.FontWeight.BOLD,
                                        color=ft.Colors.PRIMARY,
                                    ),
                                    bgcolor=ft.Colors.PRIMARY_CONTAINER,
                                    padding=ft.Padding(8, 4, 8, 4),
                                    border_radius=Radii.SM,
                                    border=ft.Border.all(1, ft.Colors.PRIMARY),
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Container(height=4),
                        # 2. Hero Action : Écouter la playlist (Action Principale #1)
                        ft.Container(
                            content=primary_button(
                                "Écouter la playlist",
                                icon=ft.Icons.PLAY_ARROW_ROUNDED,
                                tooltip="Lire la playlist (VLC ou lecteur par défaut)",
                                on_click=self._handle_vlc,
                            ),
                            width=520,
                        ),
                        ft.Container(height=2),
                        # 3. Cartouche d'Export Actuel
                        ft.Container(
                            content=ft.Column(
                                [
                                    # Ligne d'information d'emplacement
                                    ft.Row(
                                        [
                                            ft.Icon(
                                                ft.Icons.FOLDER_OUTLINED,
                                                size=16,
                                                color=ft.Colors.ON_SURFACE_VARIANT,
                                            ),
                                            self._export_status_text,
                                        ],
                                        spacing=6,
                                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    ),
                                    ft.Container(
                                        content=self._export_path_text,
                                        padding=ft.Padding(6, 4, 6, 4),
                                        bgcolor=ft.Colors.SURFACE,
                                        border_radius=Radii.SM,
                                        border=ft.Border.all(1, ft.Colors.OUTLINE),
                                    ),
                                    # Rangée d'actions sur l'export
                                    ft.Row(
                                        [
                                            secondary_button(
                                                "Ouvrir le dossier",
                                                icon=ft.Icons.FOLDER_OPEN_ROUNDED,
                                                on_click=self._handle_open_folder,
                                            ),
                                            secondary_button(
                                                "Ouvrir avec…",
                                                icon=ft.Icons.OPEN_IN_NEW_ROUNDED,
                                                tooltip="Choisir une application pour lire la playlist",
                                                on_click=self._handle_open_with,
                                            ),
                                            secondary_button(
                                                "Exporter vers…",
                                                icon=ft.Icons.DRIVE_FILE_MOVE_OUTLINED,
                                                on_click=self._handle_export_to,
                                            ),
                                        ],
                                        spacing=8,
                                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                    ),
                                    self._set_default_btn,
                                ],
                                spacing=8,
                            ),
                            padding=Spacing.MD,
                            border_radius=Radii.MD,
                            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
                            border=ft.Border.all(1, ft.Colors.OUTLINE),
                        ),
                        # 4. Progressive Disclosure : Liste des morceaux
                        ft.Container(
                            content=ft.Column(
                                [
                                    ft.GestureDetector(
                                        content=ft.Row(
                                            [
                                                self._toggle_tracks_icon,
                                                ft.Text(
                                                    f"Voir les {self.count} morceaux recommandés",
                                                    size=12,
                                                    color=ft.Colors.ON_SURFACE_VARIANT,
                                                ),
                                            ],
                                            spacing=6,
                                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                        ),
                                        on_tap=self._toggle_tracks,
                                        mouse_cursor=ft.MouseCursor.CLICK,
                                    ),
                                    self._tracks_container,
                                ],
                                spacing=6,
                            ),
                            padding=ft.Padding(2, 2, 2, 2),
                        ),
                    ],
                    tight=True,
                    spacing=10,
                ),
            ),
            # 5. Footer d'actions discrètes
            actions=[
                ft.Row(
                    [
                        ft.Row(
                            [
                                link_button(
                                    "Générer une autre playlist",
                                    icon=ft.Icons.REFRESH_ROUNDED,
                                    on_click=self._handle_regenerate,
                                ),
                                link_button(
                                    "Changer de bibliothèque",
                                    icon=ft.Icons.LIBRARY_MUSIC_OUTLINED,
                                    on_click=self._handle_change_library,
                                ),
                            ],
                            spacing=6,
                        ),
                        link_button("Fermer", on_click=self._handle_close),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                )
            ],
            actions_alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            shape=ft.RoundedRectangleBorder(radius=Radii.LG),
            on_dismiss=self._handle_close,
        )

    def _format_display_path(self, folder_path: str, file_name: str) -> str:
        """Formate le chemin de manière élégante et concise."""
        if not folder_path:
            return file_name or "AIC Playlist.m3u8"
        p = Path(folder_path)
        # Afficher les 2 derniers composants du dossier + nom de fichier
        parts = p.parts
        if len(parts) > 2:
            concise_folder = f".../{parts[-2]}/{parts[-1]}"
        else:
            concise_folder = str(p)
        return f"{concise_folder} / {file_name}"

    def _build_tracks_view(self) -> ft.ListView:
        items = []
        for i, path in enumerate(self.playlist_paths, 1):
            track_obj = app_state.library.tracks.get(path)
            title = track_obj.file_name if track_obj else Path(path).name
            mmr_str = f"{track_obj.mmr_score:.2f}" if (track_obj and track_obj.mmr_score is not None) else ""

            items.append(
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Text(
                                f"#{i:02d}",
                                size=11,
                                weight=ft.FontWeight.BOLD,
                                color=ft.Colors.PRIMARY,
                                width=28,
                            ),
                            ft.Text(
                                title,
                                size=11,
                                color=ft.Colors.ON_SURFACE,
                                overflow=ft.TextOverflow.ELLIPSIS,
                                expand=True,
                            ),
                            ft.Row(
                                [
                                    ft.Text(
                                        f"Score MMR : {mmr_str}" if mmr_str else "",
                                        size=10,
                                        color=ft.Colors.ON_SURFACE_VARIANT,
                                    ),
                                    ft.IconButton(
                                        icon=ft.Icons.PLAY_ARROW_ROUNDED,
                                        icon_size=16,
                                        icon_color=ft.Colors.ON_SURFACE_VARIANT,
                                        tooltip="Écouter ce morceau",
                                        on_click=lambda _e, p=path: self._safe_dispatch(self._on_play_track, p),
                                    ),
                                    ft.IconButton(
                                        icon=ft.Icons.FOLDER_OPEN_ROUNDED,
                                        icon_size=16,
                                        icon_color=ft.Colors.ON_SURFACE_VARIANT,
                                        tooltip="Afficher dans l'Explorateur",
                                        on_click=lambda _e, p=path: self._safe_dispatch(self._on_explore_track, p),
                                    ),
                                ],
                                spacing=2,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    padding=ft.Padding(6, 3, 6, 3),
                    border_radius=Radii.SM,
                )
            )

        if not items:
            items.append(
                ft.Text(
                    f"{self.count} morceau(x) inclus dans la playlist .m3u8",
                    size=11,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                )
            )

        return ft.ListView(controls=items, spacing=2, auto_scroll=False)

    def _toggle_tracks(self, _e=None) -> None:
        self._tracks_container.visible = not self._tracks_container.visible
        self._toggle_tracks_icon.icon = (
            ft.Icons.KEYBOARD_ARROW_UP_ROUNDED
            if self._tracks_container.visible
            else ft.Icons.KEYBOARD_ARROW_DOWN_ROUNDED
        )
        try:
            if self.page:
                self.page.update()
        except RuntimeError:
            pass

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

        self._export_status_text.value = "Exportée automatiquement dans :" if is_default else "Exportée dans :"
        self._export_path_text.value = self._format_display_path(folder_path, file_name)
        self._export_path_text.tooltip = file_path or folder_path
        self._set_default_btn.visible = not is_default

        page = self._get_page()
        if page:
            page.update()

    def mark_as_default(self) -> None:
        """Indique que l'emplacement actuel a été enregistré comme dossier par défaut."""
        self._is_current_default = True
        self._export_status_text.value = "Exportée dans (dossier par défaut) :"
        self._set_default_btn.visible = False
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

    def _handle_change_library(self, _e=None) -> None:
        self._safe_dispatch(self._on_change_library)


# Alias sémantique
RecommendationDiscoveryModal = ResultDialog
