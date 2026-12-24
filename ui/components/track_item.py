import flet as ft
from domain.track import Track
from ui.components.buttons import menu_items
from ui.design_system.spacing import Radii, Spacing

# Largeurs partagées avec les titres de colonnes de la bibliothèque
ICON_WIDTH = 40
FORMAT_WIDTH = 72
SIZE_WIDTH = 72


class TrackItem(ft.Container):
    """
    Ligne d'un morceau : j'aime, titre, format, taille, écoute et menu.

    bind() lui fait afficher un autre morceau sans recréer ses composants.
    """

    HEIGHT = 48  # Fixe : la liste en déduit la position de chaque ligne

    def __init__(self, track: Track, on_like=None, on_delete=None, on_play=None, on_explore=None):
        self.on_like = on_like
        self.on_delete = on_delete
        self.on_play = on_play
        self.on_explore = on_explore

        self.like_button = ft.IconButton(
            icon=ft.Icons.FAVORITE_BORDER, icon_size=20, width=ICON_WIDTH, on_click=self._handle_like
        )
        self._name_text = ft.Text(size=14, overflow=ft.TextOverflow.ELLIPSIS, max_lines=1, expand=True)
        self._format_text = ft.Text(size=13, width=FORMAT_WIDTH, color=ft.Colors.ON_SURFACE_VARIANT)
        self._size_text = ft.Text(
            size=13, width=SIZE_WIDTH, text_align=ft.TextAlign.RIGHT, color=ft.Colors.ON_SURFACE_VARIANT
        )

        super().__init__(
            content=ft.Row(
                [
                    self.like_button,
                    self._name_text,
                    self._format_text,
                    self._size_text,
                    ft.IconButton(
                        icon=ft.Icons.PLAY_ARROW_ROUNDED,
                        icon_color=ft.Colors.ON_SURFACE_VARIANT,
                        icon_size=20,
                        width=ICON_WIDTH,
                        tooltip="Écouter",
                        on_click=self._handle_play,
                    ),
                    ft.PopupMenuButton(
                        icon=ft.Icons.MORE_VERT,
                        icon_color=ft.Colors.ON_SURFACE_VARIANT,
                        icon_size=20,
                        width=ICON_WIDTH,
                        tooltip="Plus d'actions",
                        items=menu_items(
                            [
                                ("Afficher dans le dossier", ft.Icons.FOLDER_OPEN, self._handle_explore),
                                ("Retirer de la bibliothèque", ft.Icons.DELETE_OUTLINED, self._handle_delete),
                            ]
                        ),
                    ),
                ],
                spacing=Spacing.SM,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(horizontal=Spacing.SM),
            border_radius=Radii.SM,
            height=self.HEIGHT,
            ink=True,
            on_click=self._handle_like,
        )
        self.bind(track)

    def bind(self, track: Track) -> None:
        """Affiche ce morceau. L'appelant déclenche update()."""
        liked = track.is_liked
        self.track = track
        self._name_text.value = track.title
        self._format_text.value = track.audio_format or "AUDIO"
        self._size_text.value = track.formatted_size
        self.like_button.icon = ft.Icons.FAVORITE if liked else ft.Icons.FAVORITE_BORDER
        self.like_button.icon_color = ft.Colors.SECONDARY if liked else ft.Colors.ON_SURFACE_VARIANT
        self.like_button.tooltip = "Ne plus aimer" if liked else "Aimer"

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
