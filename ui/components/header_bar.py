import flet as ft
from core.state import app_state
from ui.components.buttons import menu_button
from ui.components.logo import logo
from ui.design_system.spacing import Radii, Spacing


class HeaderBar(ft.Container):
    """En-tête : logo, recherche et ajout de musique."""

    def __init__(self, on_search=None, on_pick_folder=None, on_pick_files=None):
        self.on_search = on_search

        self.search_entry = ft.TextField(
            hint_text="Rechercher un morceau",
            prefix_icon=ft.Icons.SEARCH,
            text_size=14,
            height=40,
            width=520,
            content_padding=10,
            filled=True,
            fill_color=ft.Colors.SURFACE,
            border_radius=Radii.BUTTON,
            border_color=ft.Colors.OUTLINE,
            focused_border_color=ft.Colors.PRIMARY,
            on_change=self._handle_search_change,
        )
        self.add_button = menu_button(
            "Ajouter de la musique",
            ft.Icons.ADD,
            [
                ("Un dossier", ft.Icons.FOLDER_OPEN, on_pick_folder),
                ("Des fichiers", ft.Icons.AUDIO_FILE_OUTLINED, on_pick_files),
            ],
            tooltip="Ajouter un dossier ou des fichiers",
        )
        self._is_loading = False

        super().__init__(
            content=ft.Row(
                [
                    ft.Row(
                        [
                            logo(44),
                            ft.Column(
                                [
                                    ft.Text("AIC", size=16, font_family="Cinzel Decorative Bold"),
                                    ft.Text(
                                        "Audio Intelligence Companion", size=12, color=ft.Colors.ON_SURFACE_VARIANT
                                    ),
                                ],
                                spacing=0,
                                alignment=ft.MainAxisAlignment.CENTER,
                            ),
                        ],
                        spacing=12,
                    ),
                    ft.Container(content=self.search_entry, expand=True, alignment=ft.Alignment.CENTER),
                    self.add_button,
                ],
                spacing=Spacing.XL,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            height=64,
            padding=ft.Padding.only(left=14, right=20),
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            border=ft.Border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE)),
        )

    def set_loading(self, loading: bool) -> None:
        """Une sélection de fichiers est ouverte ou un import est en cours."""
        self._is_loading = loading
        self.update_state()

    def update_state(self) -> None:
        has_tracks = app_state.library.total_tracks_count > 0
        self.search_entry.visible = has_tracks and app_state.session.active_nav_index == 0
        self.add_button.visible = has_tracks  # Sinon, l'écran d'accueil propose déjà l'ajout
        self.add_button.disabled = self._is_loading or app_state.is_processing
        self.add_button.opacity = 0.5 if self.add_button.disabled else 1
        try:
            self.update()
        except RuntimeError:
            pass

    def _handle_search_change(self, e) -> None:
        if self.on_search:
            self.on_search(e.control.value)
