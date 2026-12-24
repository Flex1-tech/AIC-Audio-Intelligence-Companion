"""
Thèmes clair et sombre d'AIC : associe les couleurs de colors.py aux rôles Material 3.

- primary   : cyan, l'interface (navigation, sélection, champs, curseurs, liens)
- secondary : orange, la musique (likes, analyse)
- tertiary  : vert, un état qui va bien
Le bouton principal orange est défini dans ui/components/buttons.py.
"""

import flet as ft
from ui.design_system.colors import ObsidianColors as C
from ui.design_system.spacing import Radii


def _theme(scheme: ft.ColorScheme, shadow_color: str) -> ft.Theme:
    shape = ft.RoundedRectangleBorder(radius=Radii.MD)
    return ft.Theme(
        color_scheme=scheme,
        visual_density=ft.VisualDensity.COMFORTABLE,
        dialog_theme=ft.DialogTheme(bgcolor=scheme.surface_container, shadow_color=shadow_color, shape=shape),
        card_theme=ft.CardTheme(color=scheme.surface_container, elevation=0, shape=shape),
    )


def get_dark_theme() -> ft.Theme:
    return _theme(
        ft.ColorScheme(
            primary=C.CYAN,
            on_primary=C.BG_DARK,
            primary_container=C.CYAN_CONTAINER,
            on_primary_container=C.TEXT_PRIMARY,
            secondary=C.ORANGE,
            on_secondary=C.ON_ORANGE,
            secondary_container=C.ORANGE_CONTAINER,
            on_secondary_container=C.TEXT_PRIMARY,
            tertiary=C.SUCCESS,
            on_tertiary=C.BG_DARK,
            tertiary_container=C.SUCCESS_CONTAINER,
            on_tertiary_container=C.TEXT_PRIMARY,
            surface=C.BG_DARK,
            on_surface=C.TEXT_PRIMARY,
            on_surface_variant=C.TEXT_SECONDARY,
            surface_container=C.SURFACE_DARK,
            surface_container_high=C.SURFACE_ELEVATED,
            inverse_surface=C.LIGHT_SURFACE_ELEVATED,
            on_inverse_surface=C.LIGHT_TEXT_PRIMARY,
            error=C.ERROR,
            on_error=C.BG_DARK,
            outline=C.BORDER_DARK,
        ),
        shadow_color="rgba(0, 0, 0, 0.60)",
    )


def get_light_theme() -> ft.Theme:
    return _theme(
        ft.ColorScheme(
            primary=C.LIGHT_CYAN,
            on_primary=C.TEXT_WHITE,
            primary_container=C.LIGHT_CYAN_CONTAINER,
            on_primary_container=C.LIGHT_TEXT_PRIMARY,
            secondary=C.LIGHT_ORANGE,
            on_secondary=C.TEXT_WHITE,
            secondary_container=C.LIGHT_ORANGE_CONTAINER,
            on_secondary_container=C.LIGHT_TEXT_PRIMARY,
            tertiary=C.LIGHT_SUCCESS,
            on_tertiary=C.TEXT_WHITE,
            tertiary_container=C.LIGHT_SUCCESS_CONTAINER,
            on_tertiary_container=C.LIGHT_TEXT_PRIMARY,
            surface=C.LIGHT_BG,
            on_surface=C.LIGHT_TEXT_PRIMARY,
            on_surface_variant=C.LIGHT_TEXT_SECONDARY,
            surface_container=C.LIGHT_SURFACE,
            surface_container_high=C.LIGHT_SURFACE_ELEVATED,
            inverse_surface=C.LIGHT_TEXT_PRIMARY,
            on_inverse_surface=C.TEXT_PRIMARY,
            error=C.LIGHT_ERROR,
            on_error=C.TEXT_WHITE,
            outline=C.LIGHT_BORDER,
        ),
        shadow_color="rgba(0, 0, 0, 0.20)",
    )


# Alias de rétrocompatibilité
get_obsidian_theme = get_dark_theme
