import math

import flet as ft
from core.state import app_state
from ui.components.buttons import primary_button, secondary_button
from ui.design_system.spacing import Spacing

REQUIRED_LIKES = 3
WAVE_BARS = 64


class ActionBar(ft.Container):
    """
    Barre du bas : morceaux aimés, style de la playlist et bouton de création.

    Pendant un traitement, elle montre à la place l'avancement et, si possible, un bouton pour arrêter.
    """

    def __init__(self, on_start_recommendation=None, on_cancel=None):
        self.on_start_recommendation = on_start_recommendation
        self.on_cancel = on_cancel

        self.title_text = ft.Text(size=14, weight=ft.FontWeight.W_600, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
        self.detail_text = ft.Text(size=12, color=ft.Colors.ON_SURFACE_VARIANT)

        # 0 = varié, 1 = proche des morceaux aimés
        self.lambda_slider = ft.Slider(
            min=0.0,
            max=1.0,
            divisions=100,
            value=app_state.session.lambda_mmr,
            height=24,
            padding=0,
            on_change=self._handle_slider_change,
        )
        self.style_panel = ft.Container(
            content=ft.Column(
                [
                    self.lambda_slider,
                    ft.Row(
                        [
                            ft.Text("Plus variée", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                            ft.Text("Proche de mes goûts", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                ],
                spacing=2,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            width=420,
        )

        # Onde du logo, remplie en orange au fil de l'analyse
        self._filled_bars = 0
        self.wave = ft.Row(
            [
                ft.Container(
                    width=5,
                    height=5 + abs(math.sin(i * 1.7) * math.cos(i * 0.45)) * 36,
                    border_radius=3,
                    bgcolor=ft.Colors.OUTLINE,
                )
                for i in range(WAVE_BARS)
            ],
            spacing=0,
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self.import_progress = ft.ProgressBar(color=ft.Colors.SECONDARY, bgcolor=ft.Colors.OUTLINE, border_radius=3)

        self.start_button = primary_button("Créer ma playlist", on_click=self._handle_start)
        self.stop_button = secondary_button("Arrêter", on_click=self._handle_stop)

        super().__init__(
            content=ft.Row(
                [
                    ft.Column(
                        [self.title_text, self.detail_text],
                        spacing=2,
                        width=250,
                        alignment=ft.MainAxisAlignment.CENTER,
                    ),
                    ft.Container(
                        content=ft.Stack([self.style_panel, self.wave, self.import_progress]),
                        expand=True,
                        alignment=ft.Alignment.CENTER,
                    ),
                    self.start_button,
                    self.stop_button,
                ],
                spacing=28,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            height=76,
            padding=ft.Padding.symmetric(horizontal=20, vertical=Spacing.SM),
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            border=ft.Border.only(top=ft.BorderSide(1, ft.Colors.OUTLINE)),
        )
        self.update_state()

    def update_state(self):
        library = app_state.library
        processing = app_state.is_processing
        analysing = processing and app_state.is_analysing

        if processing:
            self.title_text.value = app_state.processing_status_message
            self.detail_text.value = (
                "Les morceaux déjà analysés sont conservés" if analysing else "Cela peut prendre un moment"
            )
        else:
            liked = library.liked_tracks_count
            missing = REQUIRED_LIKES - liked
            self.title_text.value = {0: "Aucun morceau aimé", 1: "1 morceau aimé"}.get(liked, f"{liked} morceaux aimés")
            if missing <= 0:
                self.detail_text.value = "Votre playlist partira de ces morceaux"
            elif liked:
                self.detail_text.value = f"Aimez-en encore {missing} pour créer une playlist"
            else:
                self.detail_text.value = f"Aimez-en {missing} pour créer une playlist"
            self._fill_wave(0)

        self.title_text.color = ft.Colors.SECONDARY if processing else ft.Colors.ON_SURFACE
        self.style_panel.visible = self.start_button.visible = not processing
        self.start_button.disabled = not library.is_recommendation_ready
        self.wave.visible = self.stop_button.visible = analysing
        self.stop_button.disabled = not app_state.is_cancellable
        self.import_progress.visible = processing and not analysing
        # Rien à créer dans les réglages ou sans musique, mais un traitement reste toujours visible.
        self.visible = processing or (app_state.session.active_nav_index == 0 and library.total_tracks_count > 0)
        self._safe_update(self)

    def update_progress(self, done: int = 0, total: int = 0) -> None:
        """Rafraîchit seulement l'avancement, sans reconstruire la liste des morceaux."""
        self.title_text.value = app_state.processing_status_message
        self._safe_update(self.title_text)
        if total and self._fill_wave(WAVE_BARS * done // total):
            self._safe_update(self.wave)

    def _fill_wave(self, count: int) -> bool:
        """Colore les premières barres. Retourne False si rien ne change."""
        if count == self._filled_bars:
            return False
        for index, bar in enumerate(self.wave.controls):
            bar.bgcolor = ft.Colors.SECONDARY if index < count else ft.Colors.OUTLINE
        self._filled_bars = count
        return True

    @staticmethod
    def _safe_update(control: ft.Control) -> None:
        try:
            control.update()
        except RuntimeError:
            pass

    def _handle_slider_change(self, e):
        app_state.session.lambda_mmr = round(float(e.control.value), 2)

    def _handle_start(self, e):
        if self.on_start_recommendation:
            self.on_start_recommendation()

    def _handle_stop(self, e):
        if app_state.is_cancellable and self.on_cancel:
            self.on_cancel()
            self.stop_button.disabled = True
            self._safe_update(self.stop_button)
            self.update_progress()
