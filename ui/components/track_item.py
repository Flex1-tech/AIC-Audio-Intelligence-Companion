import flet as ft
from domain.track import Track
from ui.design_system.colors import ObsidianColors
from ui.design_system.spacing import Radii, Spacing


class TrackItem(ft.Container):
    """
    Carte réutilisable affichant un morceau audio avec métadonnées, BLAKE3 hash et bouton like.

    bind() lui fait afficher un autre morceau sans recréer ses composants.
    """

    HEIGHT = 58  # Fixe : la liste en déduit la position de chaque ligne

    def __init__(self, track: Track, on_like=None, on_delete=None, on_play=None, on_explore=None):
        self.on_like = on_like
        self.on_delete = on_delete
        self.on_play = on_play
        self.on_explore = on_explore

        # Heart Icon Button
        self.like_button = ft.IconButton(
            icon=ft.Icons.FAVORITE_BORDER,
            icon_size=20,
            on_click=self._handle_like,
        )

        self._note_icon = ft.Icon(ft.Icons.MUSIC_NOTE, size=20)
        self._name_text = ft.Text(
            size=14,
            weight=ft.FontWeight.W_500,
            overflow=ft.TextOverflow.ELLIPSIS,
            max_lines=1,
        )
        self._size_text = ft.Text(size=11, color=ft.Colors.ON_SURFACE_VARIANT)
        self._format_text = ft.Text(size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.ON_SURFACE_VARIANT)
        self._hash_text = ft.Text(size=10, font_family="monospace", color=ft.Colors.ON_SURFACE_VARIANT)

        # Format Badge (ex: MP3, FLAC)
        format_badge = ft.Container(
            content=self._format_text,
            padding=ft.Padding.symmetric(horizontal=6, vertical=2),
            border_radius=Radii.SM,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
        )

        # Hash Badge
        hash_badge = ft.Container(
            content=self._hash_text,
            padding=ft.Padding.symmetric(horizontal=6, vertical=2),
            border_radius=Radii.SM,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
        )

        super().__init__(
            content=ft.Row(
                [
                    # Gauche : Icône + Nom + Métadonnées
                    ft.Row(
                        [
                            self._note_icon,
                            ft.Column(
                                [
                                    self._name_text,
                                    ft.Row(
                                        [
                                            format_badge,
                                            self._size_text,
                                            hash_badge,
                                        ],
                                        spacing=8,
                                    ),
                                ],
                                spacing=2,
                                expand=True,
                            ),
                        ],
                        spacing=12,
                        expand=True,
                    ),
                    # Droite : Actions (Écouter, Explorer, Like & Delete)
                    ft.Row(
                        [
                            ft.IconButton(
                                icon=ft.Icons.PLAY_ARROW_ROUNDED,
                                icon_color=ft.Colors.ON_SURFACE_VARIANT,
                                icon_size=18,
                                tooltip="Écouter",
                                on_click=self._handle_play,
                            ),
                            ft.IconButton(
                                icon=ft.Icons.FOLDER_OPEN_ROUNDED,
                                icon_color=ft.Colors.ON_SURFACE_VARIANT,
                                icon_size=18,
                                tooltip="Afficher dans l'Explorateur",
                                on_click=self._handle_explore,
                            ),
                            self.like_button,
                            ft.IconButton(
                                icon=ft.Icons.DELETE_OUTLINED,
                                icon_color=ft.Colors.ON_SURFACE_VARIANT,
                                icon_size=18,
                                tooltip="Retirer de la liste",
                                on_click=self._handle_delete,
                            ),
                        ],
                        spacing=2,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(horizontal=Spacing.MD, vertical=Spacing.SM),
            border_radius=Radii.MD,
            bgcolor=ft.Colors.SURFACE_CONTAINER,  # = SURFACE_DARK via ColorScheme
            height=self.HEIGHT,
            on_click=self._handle_like,
        )
        self.bind(track)

    def bind(self, track: Track) -> None:
        """Affiche ce morceau. L'appelant déclenche update()."""
        liked = track.is_liked
        self.track = track
        self._name_text.value = track.file_name
        self._size_text.value = track.formatted_size
        self._format_text.value = track.audio_format or "AUDIO"
        self._hash_text.value = track.short_hash
        self._note_icon.color = ObsidianColors.PRIMARY if liked else ft.Colors.ON_SURFACE_VARIANT
        self.like_button.icon = ft.Icons.FAVORITE if liked else ft.Icons.FAVORITE_BORDER
        self.like_button.icon_color = ObsidianColors.HEART_RED if liked else ft.Colors.ON_SURFACE_VARIANT
        self.like_button.tooltip = "Morceau liké" if liked else "Liker ce morceau"
        self.border = ft.Border.all(1, ObsidianColors.PRIMARY if liked else ft.Colors.OUTLINE)

    def _handle_like(self, e=None):
        if self.on_like:
            self.on_like(self.track.file_path)

    def _handle_delete(self, e=None):
        if self.on_delete:
            self.on_delete(self.track.file_path)

    def _handle_play(self, e=None):
        if self.on_play:
            self.on_play(self.track.file_path)

    def _handle_explore(self, e=None):
        if self.on_explore:
            self.on_explore(self.track.file_path)
