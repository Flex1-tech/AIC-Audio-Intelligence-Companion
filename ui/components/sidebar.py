import flet as ft


class Sidebar(ft.Container):
    """
    Rail de navigation latéral style Obsidian / Linear.

    L'écran actif est en cyan, la couleur de l'interface.
    """

    def __init__(self, selected_index: int = 0, on_change=None):
        self.on_change_callback = on_change
        self.selected_index = selected_index

        self.rail = ft.NavigationRail(
            selected_index=selected_index,
            label_type=ft.NavigationRailLabelType.ALL,
            indicator_color=ft.Colors.PRIMARY_CONTAINER,
            min_width=72,
            min_extended_width=180,
            group_alignment=-0.9,
            destinations=[
                ft.NavigationRailDestination(
                    icon=ft.Icons.LIBRARY_MUSIC_OUTLINED,
                    selected_icon=ft.Icon(ft.Icons.LIBRARY_MUSIC, color=ft.Colors.PRIMARY),
                    label="Bibliothèque",
                ),
                ft.NavigationRailDestination(
                    icon=ft.Icons.QUERY_STATS_OUTLINED,
                    selected_icon=ft.Icon(ft.Icons.QUERY_STATS, color=ft.Colors.PRIMARY),
                    label="Télémétrie IA",
                ),
                ft.NavigationRailDestination(
                    icon=ft.Icons.SETTINGS_OUTLINED,
                    selected_icon=ft.Icon(ft.Icons.SETTINGS, color=ft.Colors.PRIMARY),
                    label="Réglages",
                ),
            ],
            on_change=self._on_nav_change,
        )

        super().__init__(
            content=self.rail,
            border=ft.Border.only(right=ft.BorderSide(1, ft.Colors.OUTLINE)),
        )

    def _on_nav_change(self, e):
        self.selected_index = e.control.selected_index
        if self.on_change_callback:
            self.on_change_callback(self.selected_index)
