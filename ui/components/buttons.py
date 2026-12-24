"""
ui/components/buttons.py
------------------------
Les quatre boutons d'AIC. Un écran a au plus un bouton principal (orange).
Les couleurs viennent du thème, donc chaque bouton s'adapte au mode clair et sombre.
"""

import flet as ft
from ui.design_system.colors import ObsidianColors
from ui.design_system.spacing import Radii

PRIMARY_HEIGHT = 44
SECONDARY_HEIGHT = 40


def _style(horizontal_padding: int, **colors) -> ft.ButtonStyle:
    return ft.ButtonStyle(
        shape=ft.RoundedRectangleBorder(radius=Radii.BUTTON),
        padding=ft.Padding.symmetric(horizontal=horizontal_padding),
        text_style=ft.TextStyle(size=13, weight=ft.FontWeight.W_600),
        icon_size=18,
        mouse_cursor={
            ft.ControlState.DISABLED: ft.MouseCursor.FORBIDDEN,
            ft.ControlState.DEFAULT: ft.MouseCursor.CLICK,
        },
        **colors,
    )


def _filled_style(background: str, hover: str, foreground: str) -> ft.ButtonStyle:
    foregrounds = {ft.ControlState.DISABLED: ft.Colors.ON_SURFACE_VARIANT, ft.ControlState.DEFAULT: foreground}
    return _style(
        20,
        bgcolor={
            ft.ControlState.DISABLED: ft.Colors.SURFACE_CONTAINER_HIGH,
            ft.ControlState.HOVERED: hover,
            ft.ControlState.DEFAULT: background,
        },
        color=foregrounds,
        icon_color=foregrounds,
    )


def primary_button(text: str, icon=None, on_click=None, **kwargs) -> ft.FilledButton:
    """L'action principale de l'écran."""
    style = _filled_style(ObsidianColors.ORANGE, ObsidianColors.ORANGE_HOVER, ObsidianColors.ON_ORANGE)
    return ft.FilledButton(content=text, icon=icon, style=style, height=PRIMARY_HEIGHT, on_click=on_click, **kwargs)


def danger_button(text: str, icon=None, on_click=None, **kwargs) -> ft.FilledButton:
    """Confirme une action irréversible."""
    style = _filled_style(ObsidianColors.ERROR_BG, ObsidianColors.ERROR_HOVER, ObsidianColors.TEXT_WHITE)
    return ft.FilledButton(content=text, icon=icon, style=style, height=SECONDARY_HEIGHT, on_click=on_click, **kwargs)


def secondary_button(text: str, icon=None, on_click=None, **kwargs) -> ft.OutlinedButton:
    """Toutes les autres actions."""
    foregrounds = {
        ft.ControlState.DISABLED: ft.Colors.ON_SURFACE_VARIANT,
        ft.ControlState.DEFAULT: ft.Colors.ON_SURFACE,
    }
    style = _style(
        16,
        color=foregrounds,
        icon_color=foregrounds,
        side={
            ft.ControlState.HOVERED: ft.BorderSide(1, ft.Colors.ON_SURFACE_VARIANT),
            ft.ControlState.DEFAULT: ft.BorderSide(1, ft.Colors.OUTLINE),
        },
    )
    return ft.OutlinedButton(content=text, icon=icon, style=style, height=SECONDARY_HEIGHT, on_click=on_click, **kwargs)


def link_button(text: str, icon=None, on_click=None, **kwargs) -> ft.TextButton:
    """Action discrète, sans cadre."""
    style = _style(10, color=ft.Colors.PRIMARY, icon_color=ft.Colors.PRIMARY)
    return ft.TextButton(content=text, icon=icon, style=style, height=SECONDARY_HEIGHT, on_click=on_click, **kwargs)
