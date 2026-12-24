"""
tests/test_colors_buttons.py
----------------------------
Les couleurs doivent rester lisibles en clair comme en sombre, et l'orange réservé à la musique.
"""

import re
from pathlib import Path

import flet as ft
import pytest

from ui.components.action_bar import ActionBar
from ui.components.buttons import danger_button, link_button, primary_button, secondary_button
from ui.design_system.theme import get_dark_theme, get_light_theme

ROOT = Path(__file__).resolve().parent.parent
SCHEMES = {"sombre": get_dark_theme().color_scheme, "clair": get_light_theme().color_scheme}


def contrast(a: str, b: str) -> float:
    """Rapport de contraste WCAG entre deux couleurs #RRGGBB."""

    def luminance(color):
        channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("scheme", SCHEMES.values(), ids=SCHEMES)
def test_text_is_readable(scheme):
    surfaces = ["surface", "surface_container", "surface_container_high"]
    texts = ["on_surface", "on_surface_variant", "primary", "secondary", "tertiary", "error"]
    pairs = [(text, surface) for text in texts for surface in surfaces]
    pairs += [(f"on_{role}", role) for role in ("primary", "secondary", "tertiary", "error", "inverse_surface")]
    pairs += [(f"on_{role}_container", f"{role}_container") for role in ("primary", "secondary", "tertiary")]
    pairs += [("primary", "primary_container")]
    too_low = {}
    for text, background in pairs:
        ratio = contrast(getattr(scheme, text), getattr(scheme, background))
        if ratio < 4.5:
            too_low[text, background] = round(ratio, 2)
    assert not too_low


@pytest.mark.parametrize("button", [primary_button("Ok"), danger_button("Ok")], ids=["principal", "danger"])
def test_filled_buttons_are_readable(button):
    style = button.style
    for state in (ft.ControlState.DEFAULT, ft.ControlState.HOVERED):
        text = style.color.get(state, style.color[ft.ControlState.DEFAULT])
        assert contrast(text, style.bgcolor[state]) >= 4.5


def test_buttons_share_one_shape_and_two_heights():
    buttons = [make("Ok") for make in (primary_button, secondary_button, danger_button, link_button)]
    assert len({b.style.shape.radius for b in buttons}) == 1
    assert [b.height for b in buttons] == [44, 40, 40, 40]


def test_screens_use_shared_buttons_and_theme_colors():
    """Un bouton ou une couleur écrits à la main échapperaient aux règles communes."""
    exempt = {"buttons.py", "splash_screen.py"}
    for path in [*ROOT.glob("ui/components/*.py"), *ROOT.glob("ui/views/*.py")]:
        if path.name in exempt:
            continue
        source = path.read_text(encoding="utf-8")
        assert not re.search(r"ft\.(Filled|Outlined|Text|Elevated)Button\(", source), path.name
        assert "ObsidianColors" not in source and not re.search(r'"#[0-9A-Fa-f]{6}', source), path.name


def test_start_button_follows_the_analysis(monkeypatch):
    from core.state import app_state

    bar = ActionBar()
    monkeypatch.setattr(app_state, "is_processing", True)
    monkeypatch.setattr(app_state, "is_cancellable", True)
    bar.update_state()
    assert bar.start_button.disabled and isinstance(bar.start_button.icon, ft.ProgressRing)
    assert bar.reset_button.content == "Arrêter l'analyse" and not bar.reset_button.disabled
    monkeypatch.setattr(app_state, "is_processing", False)
    bar.update_state()
    assert bar.start_button.icon == ft.Icons.AUTO_AWESOME
    assert bar.reset_button.content == "Réinitialiser"
