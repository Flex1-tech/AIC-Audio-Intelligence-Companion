import flet as ft
from ui.components.buttons import primary_button, secondary_button
from ui.design_system.spacing import Spacing
from core.state import app_state


class ActionBar(ft.Container):
    """
    Barre de contrôle du bas (Sticky Bottom Bar) avec slider MMR et bouton de recommandation principal.

    Pendant une analyse, le bouton Réinitialiser sert à l'arrêter.
    """

    def __init__(self, on_start_recommendation=None, on_reset=None, on_cancel=None):
        self.on_cancel = on_cancel
        self.on_start_recommendation = on_start_recommendation
        self.on_reset = on_reset

        # Slider MMR Lambda (0.00 = Diversité, 1.00 = Pertinence)
        self.lambda_slider = ft.Slider(
            min=0.0,
            max=1.0,
            divisions=100,
            value=app_state.session.lambda_mmr,
            label="{value}",
            width=160,
            on_change=self._handle_slider_change,
        )

        self.lambda_text = ft.Text(
            f"λ = {app_state.session.lambda_mmr:.2f}",
            size=12,
            weight=ft.FontWeight.W_600,
            color=ft.Colors.PRIMARY,
        )

        self.status_text = ft.Text(
            "0 morceau(x) importé(s) | 0/3 Likés",
            size=13,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )

        self.reset_button = secondary_button("Réinitialiser", on_click=self._handle_reset)
        self.start_button = primary_button(
            "Générer la Playlist IA (MMR)",
            icon=ft.Icons.AUTO_AWESOME,
            disabled=True,
            on_click=self._handle_start,
        )

        super().__init__(
            content=ft.Row(
                [
                    # Gauche : Stats & Slider MMR
                    ft.Row(
                        [
                            self.status_text,
                            ft.Container(
                                width=1,
                                height=20,
                                bgcolor=ft.Colors.OUTLINE,
                            ),
                            ft.Row(
                                [
                                    ft.Text(
                                        "Balance MMR :",
                                        size=12,
                                        color=ft.Colors.ON_SURFACE_VARIANT,
                                    ),
                                    self.lambda_slider,
                                    self.lambda_text,
                                ],
                                spacing=6,
                            ),
                        ],
                        spacing=16,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    # Droite : Actions (Reset & Start)
                    ft.Row(
                        [
                            self.reset_button,
                            self.start_button,
                        ],
                        spacing=12,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(horizontal=Spacing.LG, vertical=Spacing.MD),
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            border=ft.Border.only(top=ft.BorderSide(1, ft.Colors.OUTLINE)),
        )

    def update_state(self):
        lib = app_state.library
        liked_cnt = lib.liked_tracks_count
        ready = lib.is_recommendation_ready
        processing = app_state.is_processing

        if processing:
            self.status_text.value = app_state.processing_status_message or "Génération des recommandations en cours…"
            self.status_text.color = ft.Colors.SECONDARY
            self.start_button.content = "Génération en cours…"
            self.start_button.icon = ft.ProgressRing(width=16, height=16, stroke_width=2.5, color=ft.Colors.SECONDARY)
        else:
            self.status_text.value = f"{lib.total_tracks_count} morceau(x) importé(s) | {liked_cnt}/3 Likés (Requis: 3)"
            self.status_text.color = ft.Colors.ON_SURFACE if ready else ft.Colors.ON_SURFACE_VARIANT
            self.start_button.content = "Générer la Playlist IA (MMR)"
            self.start_button.icon = ft.Icons.AUTO_AWESOME

        self.start_button.disabled = not ready or processing
        self.lambda_slider.disabled = processing
        # Pendant une analyse, ce bouton sert à l'arrêter.
        cancellable = processing and app_state.is_cancellable
        self.reset_button.content = "Arrêter l'analyse" if cancellable else "Réinitialiser"
        self.reset_button.disabled = processing and not cancellable

        try:
            self.update()
        except RuntimeError:
            pass

    def update_progress(self) -> None:
        """Rafraîchit seulement le texte d'état, sans reconstruire la liste des morceaux."""
        self.status_text.value = app_state.processing_status_message
        try:
            self.status_text.update()
        except RuntimeError:
            pass

    def _handle_slider_change(self, e):
        val = round(float(e.control.value), 2)
        app_state.session.lambda_mmr = val
        self.lambda_text.value = f"λ = {val:.2f}"
        try:
            self.lambda_text.update()
        except RuntimeError:
            pass

    def _handle_start(self, e):
        if self.on_start_recommendation:
            self.on_start_recommendation()

    def _handle_reset(self, e):
        if app_state.is_processing:
            if app_state.is_cancellable and self.on_cancel:
                self.on_cancel()
                self.reset_button.disabled = True
                self.reset_button.update()
                self.update_progress()
            return
        if self.on_reset:
            self.on_reset()
