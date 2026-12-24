import flet as ft
from core.state import app_state
from ui.components.action_bar import ActionBar
from ui.components.header_bar import HeaderBar
from ui.components.sidebar import Sidebar
from ui.views.library_view import LibraryView
from ui.views.settings_view import SettingsView


class MainLayout(ft.Column):
    """Assemble l'en-tête, la navigation, l'écran affiché et la barre du bas."""

    def __init__(
        self,
        on_pick_files=None,
        on_pick_folder=None,
        on_like_track=None,
        on_delete_track=None,
        on_search=None,
        on_start_recommendation=None,
        on_reset=None,
        on_cancel=None,
        on_theme_change=None,
        on_pick_export_folder=None,
        on_pick_vlc=None,
        on_copy_log=None,
        on_play_track=None,
        on_explore_track=None,
    ):
        self.header_bar = HeaderBar(on_search=on_search, on_pick_folder=on_pick_folder, on_pick_files=on_pick_files)
        self.sidebar = Sidebar(selected_index=0, on_change=self._on_navigation_change)

        self.library_view = LibraryView(
            on_pick_files=on_pick_files,
            on_pick_folder=on_pick_folder,
            on_like_track=on_like_track,
            on_delete_track=on_delete_track,
            on_play_track=on_play_track,
            on_explore_track=on_explore_track,
        )
        self.settings_view = SettingsView(
            on_pick_export_folder=on_pick_export_folder,
            on_pick_vlc=on_pick_vlc,
            on_theme_change=on_theme_change,
            on_reset=on_reset,
            on_copy_log=on_copy_log,
        )
        self.workspace_container = ft.Container(content=self.library_view, expand=True)
        self.action_bar = ActionBar(on_start_recommendation=on_start_recommendation, on_cancel=on_cancel)

        super().__init__(
            controls=[
                self.header_bar,
                ft.Row([self.sidebar, self.workspace_container], expand=True, spacing=0),
                self.action_bar,
            ],
            spacing=0,
            expand=True,
        )

    def _on_navigation_change(self, index: int):
        app_state.session.active_nav_index = index
        if index == 0:
            self.workspace_container.content = self.library_view
            self.library_view.refresh_tracks(from_top=True)  # Réaffichée, la liste repart du haut
        else:
            self.workspace_container.content = self.settings_view
            self.settings_view.refresh()
        try:
            self.workspace_container.update()
        except RuntimeError:
            pass
        self.header_bar.update_state()
        self.action_bar.update_state()

    def set_loading(self, loading: bool) -> None:
        """Bloque l'ajout de musique pendant une sélection de fichiers ou un import."""
        self.header_bar.set_loading(loading)
        self.library_view.set_loading(loading)

    def clear_filters(self) -> None:
        """Montre toute la bibliothèque. L'appelant déclenche update_all()."""
        app_state.session.filter_liked_only = False
        app_state.session.search_query = ""
        self.header_bar.search_entry.value = ""

    def update_all(self):
        self.header_bar.update_state()
        self.library_view.refresh_tracks()
        self.settings_view.refresh()
        self.action_bar.update_state()
