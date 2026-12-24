import flet as ft
from core.state import app_state
from ui.components.buttons import PRIMARY_HEIGHT, primary_button, secondary_button
from ui.components.logo import logo
from ui.components.track_item import FORMAT_WIDTH, ICON_WIDTH, SIZE_WIDTH
from ui.components.track_list import SCROLLBAR_SPACE, TrackList
from ui.design_system.spacing import Spacing


class LibraryView(ft.Container):
    """La liste des morceaux avec ses filtres, ou l'écran d'accueil tant qu'il n'y a pas de musique."""

    def __init__(
        self,
        on_pick_files=None,
        on_pick_folder=None,
        on_like_track=None,
        on_delete_track=None,
        on_play_track=None,
        on_explore_track=None,
    ):
        # ── Écran d'accueil ──────────────────────────────────────────────────
        self._btn_folder = primary_button("Choisir un dossier", on_click=on_pick_folder)
        self._btn_files = secondary_button("Choisir des fichiers", on_click=on_pick_files)
        self._btn_files.height = PRIMARY_HEIGHT  # Aligné sur son voisin
        self.welcome = ft.Container(
            content=ft.Column(
                [
                    logo(120),
                    ft.Container(height=Spacing.SM),
                    ft.Text("Ajoutez votre musique", size=20, weight=ft.FontWeight.BOLD),
                    ft.Text(
                        "Choisissez un dossier : AIC trouve les morceaux et crée des playlists "
                        "à partir de ceux que vous aimez.",
                        width=400,
                        text_align=ft.TextAlign.CENTER,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    ),
                    ft.Container(height=Spacing.SM),
                    ft.Row([self._btn_folder, self._btn_files], spacing=10, alignment=ft.MainAxisAlignment.CENTER),
                ],
                spacing=6,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            alignment=ft.Alignment.CENTER,
            expand=True,
        )

        # ── Filtres ──────────────────────────────────────────────────────────
        self.all_chip = self._filter_chip(liked_only=False)
        self.liked_chip = self._filter_chip(liked_only=True)

        # ── Liste ────────────────────────────────────────────────────────────
        self._no_match_text = ft.Text(color=ft.Colors.ON_SURFACE_VARIANT)
        self.no_match = ft.Container(content=self._no_match_text, alignment=ft.Alignment.CENTER, padding=40)
        self.track_list = TrackList(
            empty_state=self.no_match,
            on_like=on_like_track,
            on_delete=on_delete_track,
            on_play=on_play_track,
            on_explore=on_explore_track,
        )
        self._shown_filter = None  # (recherche, aimés uniquement) de la liste affichée
        self._is_loading = False

        self.library = ft.Column(
            [
                ft.Row(
                    [
                        ft.Text("Bibliothèque", size=18, weight=ft.FontWeight.BOLD),
                        ft.Container(width=Spacing.XS),
                        self.all_chip,
                        self.liked_chip,
                    ],
                    spacing=Spacing.SM,
                ),
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Container(width=ICON_WIDTH),
                            self._column_title("Titre", expand=True),
                            self._column_title("Format", width=FORMAT_WIDTH),
                            self._column_title("Taille", width=SIZE_WIDTH, text_align=ft.TextAlign.RIGHT),
                            ft.Container(width=2 * ICON_WIDTH + Spacing.SM),
                        ],
                        spacing=Spacing.SM,
                    ),
                    height=30,
                    margin=ft.Margin.only(right=SCROLLBAR_SPACE),
                    padding=ft.Padding.symmetric(horizontal=Spacing.SM),
                    border=ft.Border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE)),
                ),
                ft.Container(content=self.track_list, expand=True),
            ],
            spacing=Spacing.XS,
            expand=True,
        )

        super().__init__(
            content=ft.Column([self.welcome, self.library], spacing=0, expand=True),
            padding=ft.Padding.only(left=20, top=Spacing.MD, right=Spacing.SM),
            expand=True,
        )
        self.refresh_tracks()

    def _filter_chip(self, liked_only: bool) -> ft.Chip:
        def select(_e) -> None:
            app_state.session.filter_liked_only = liked_only
            self.refresh_tracks()

        return ft.Chip(
            label=ft.Text(size=13),
            selected_color=ft.Colors.PRIMARY_CONTAINER,
            show_checkmark=False,
            shape=ft.StadiumBorder(),
            on_select=select,
        )

    @staticmethod
    def _column_title(text: str, **kwargs) -> ft.Text:
        return ft.Text(text, size=12, color=ft.Colors.ON_SURFACE_VARIANT, **kwargs)

    def set_loading(self, loading: bool) -> None:
        """Une sélection de fichiers est ouverte ou un import est en cours."""
        self._is_loading = loading
        self._refresh_welcome()
        try:
            self.welcome.update()
        except RuntimeError:
            pass

    def _refresh_welcome(self) -> None:
        self._btn_folder.disabled = self._btn_files.disabled = self._is_loading or app_state.is_processing

    def refresh_tracks(self, from_top: bool = False) -> None:
        """Met à jour les morceaux affichés. Ne crée des lignes que pour ce qui tient à l'écran."""
        self._refresh_welcome()
        query = app_state.session.search_query.lower()
        liked_only = app_state.session.filter_liked_only
        tracks = list(app_state.library.tracks.values())
        liked = [track for track in tracks if track.is_liked]
        shown = [track for track in (liked if liked_only else tracks) if query in track.file_name.lower()]

        self.welcome.visible = not tracks
        self.library.visible = bool(tracks)
        self.all_chip.label.value = f"Tous · {self._count(tracks)}"
        self.liked_chip.label.value = f"Aimés · {self._count(liked)}"
        self.all_chip.selected = not liked_only
        self.liked_chip.selected = liked_only
        if liked_only and not liked:
            self._no_match_text.value = "Cliquez sur le cœur d'un morceau pour le retrouver ici."
        else:
            self._no_match_text.value = "Aucun morceau ne correspond à votre recherche."

        filter_changed = self._shown_filter != (query, liked_only)
        self._shown_filter = (query, liked_only)
        self.track_list.set_tracks(shown, show_empty_state=not shown, from_top=from_top or filter_changed)
        try:
            self.update()
        except RuntimeError:
            return  # Vue non affichée : sa liste commencera en haut
        if filter_changed:
            self.page.run_task(self.track_list.scroll_to, offset=0)

    @staticmethod
    def _count(tracks: list) -> str:
        return f"{len(tracks):,}".replace(",", "\u202f")
