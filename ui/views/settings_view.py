import flet as ft
from core.state import app_state
from core.version import COPYRIGHT, LICENSE_NAME, __version__
from ui.components.buttons import link_button, menu_button, secondary_button
from ui.design_system.spacing import Spacing

THEMES = {
    "system": ("Suivre le système", ft.Icons.BRIGHTNESS_AUTO_OUTLINED),
    "light": ("Clair", ft.Icons.LIGHT_MODE_OUTLINED),
    "dark": ("Sombre", ft.Icons.DARK_MODE_OUTLINED),
}


class SettingsView(ft.Container):
    """Réglages : un par ligne, avec sa valeur actuelle et l'action pour le changer."""

    def __init__(
        self, on_pick_export_folder=None, on_pick_vlc=None, on_theme_change=None, on_reset=None, on_copy_log=None
    ):
        self._on_theme_change = on_theme_change

        self.export_text = self._detail()
        self.vlc_text = self._detail()
        self.vlc_auto_button = link_button("Automatique", on_click=self._handle_vlc_auto)
        self.theme_text = self._detail()
        self.log_text = self._detail()

        super().__init__(
            content=ft.Column(
                [
                    ft.Text("Réglages", size=18, weight=ft.FontWeight.BOLD),
                    self._row(
                        "Dossier des playlists",
                        self.export_text,
                        secondary_button("Changer", on_click=on_pick_export_folder),
                    ),
                    self._row(
                        "Lecteur VLC",
                        self.vlc_text,
                        self.vlc_auto_button,
                        secondary_button("Changer", on_click=on_pick_vlc),
                    ),
                    self._row(
                        "Apparence",
                        self.theme_text,
                        menu_button(
                            "Changer",
                            ft.Icons.EXPAND_MORE,
                            [(text, icon, self._theme_handler(mode)) for mode, (text, icon) in THEMES.items()],
                            tooltip="Choisir le thème",
                        ),
                    ),
                    self._row(
                        "Vider la bibliothèque",
                        self._detail("Retire les morceaux et les j'aime d'AIC. Vos fichiers ne sont pas supprimés."),
                        secondary_button("Vider…", on_click=lambda _e: on_reset() if on_reset else None),
                    ),
                    self._row("Journal", self.log_text, secondary_button("Copier", on_click=on_copy_log)),
                    self._row(
                        "À propos",
                        self._detail(
                            f"AIC {__version__} · Tout reste sur votre ordinateur\n"
                            f"{COPYRIGHT} · Licence {LICENSE_NAME}, usage non commercial uniquement\n"
                            "Modèle MusiCNN © Universitat Pompeu Fabra · Détails dans LICENSE et THIRD_PARTY_NOTICES.md"
                        ),
                    ),
                ],
                width=820,
                spacing=0,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=ft.Padding.only(left=24, top=18, right=24),
            alignment=ft.Alignment.TOP_LEFT,
            expand=True,
        )
        self.refresh()

    @staticmethod
    def _detail(text: str = "") -> ft.Text:
        return ft.Text(text, size=12, color=ft.Colors.ON_SURFACE_VARIANT)

    @staticmethod
    def _row(title: str, detail: ft.Text, *actions: ft.Control) -> ft.Container:
        return ft.Container(
            content=ft.Row(
                [
                    ft.Column([ft.Text(title, size=14, weight=ft.FontWeight.W_600), detail], spacing=2, expand=True),
                    *actions,
                ],
                spacing=Spacing.SM,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(vertical=Spacing.LG),
            border=ft.Border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE)),
        )

    def refresh(self) -> None:
        """Affiche les valeurs actuelles des réglages."""
        session = app_state.session
        self.export_text.value = session.get_effective_export_folder()
        if session.vlc_custom_path:
            self.vlc_text.value = session.vlc_custom_path
        elif app_state.detected_vlc_path is None:
            self.vlc_text.value = "Recherche en cours…"
        elif app_state.detected_vlc_path:
            self.vlc_text.value = "Trouvé automatiquement"
        else:
            self.vlc_text.value = "Introuvable. Les playlists s'ouvrent avec votre lecteur habituel."
        self.vlc_auto_button.visible = bool(session.vlc_custom_path)
        self.theme_text.value = {"system": "Suit le thème du système"}.get(
            session.theme_mode, f"Thème {THEMES[session.theme_mode][0].lower()}"
        )
        analysed = app_state.total_embeddings_in_db
        self.log_text.value = f"Utile pour signaler un problème. Morceaux déjà analysés : {analysed}."
        try:
            self.update()
        except RuntimeError:
            pass

    def _theme_handler(self, mode: str):
        def choose(_e) -> None:
            if self._on_theme_change:
                self._on_theme_change(mode)
            self.refresh()

        return choose

    def _handle_vlc_auto(self, _e) -> None:
        app_state.session.vlc_custom_path = ""
        self.refresh()
