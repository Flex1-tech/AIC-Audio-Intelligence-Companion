import flet as ft
from utils.path_utils import get_asset_path


def logo(size: int) -> ft.Image:
    """Logo simplifié : l'onde a 8 barres au lieu de 70, pour rester nette en petit."""
    path = get_asset_path("logo_small.svg")
    return ft.Image(
        src=str(path.resolve()) if path and path.exists() else "logo_small.svg",
        width=size,
        height=size,
        fit=ft.BoxFit.CONTAIN,
        semantics_label="AIC",
    )
