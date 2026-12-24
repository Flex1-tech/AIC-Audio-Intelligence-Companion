"""
tests/test_layout.py
--------------------
Ce que chaque écran montre selon l'état de l'application.
"""

import flet as ft
import pytest

from core.state import app_state
from domain.session import SessionState
from domain.track import Track
from ui.components.action_bar import WAVE_BARS, ActionBar
from ui.components.result_dialog import ResultDialog
from ui.components.track_item import TrackItem
from ui.views.main_layout import MainLayout


@pytest.fixture(autouse=True)
def state(monkeypatch):
    """État vide et isolé, restauré après chaque test."""
    monkeypatch.setattr(app_state, "session", SessionState())
    monkeypatch.setattr(app_state.library, "tracks", {})
    for name in ("is_processing", "is_analysing", "is_cancellable"):
        monkeypatch.setattr(app_state, name, False)
    monkeypatch.setattr(app_state, "detected_vlc_path", None)
    return app_state


def add_tracks(count, liked=0):
    for i in range(count):
        app_state.library.tracks[f"/m/{i}.mp3"] = Track(file_path=f"/m/{i}.mp3", is_liked=i < liked)


def test_first_launch_only_offers_to_add_music():
    layout = MainLayout()
    layout.update_all()
    assert layout.library_view.welcome.visible
    assert not layout.header_bar.search_entry.visible
    assert not layout.header_bar.add_button.visible
    assert not layout.action_bar.visible


def test_library_shows_search_add_and_playlist_bar():
    add_tracks(5)
    layout = MainLayout()
    layout.update_all()
    assert layout.header_bar.search_entry.visible and layout.header_bar.add_button.visible
    assert layout.action_bar.visible and layout.action_bar.start_button.visible


def test_settings_hide_search_and_playlist_bar_except_during_work():
    add_tracks(5)
    layout = MainLayout()
    layout._on_navigation_change(1)
    assert layout.workspace_container.content is layout.settings_view
    assert not layout.header_bar.search_entry.visible
    assert not layout.action_bar.visible
    app_state.is_processing = True
    layout.update_all()
    assert layout.action_bar.visible


@pytest.mark.parametrize(
    "liked, title, detail, ready",
    [
        (0, "Aucun morceau aimé", "Aimez-en 3 pour créer une playlist", False),
        (1, "1 morceau aimé", "Aimez-en encore 2 pour créer une playlist", False),
        (3, "3 morceaux aimés", "Votre playlist partira de ces morceaux", True),
    ],
)
def test_bar_says_how_many_likes_are_missing(liked, title, detail, ready):
    add_tracks(5, liked)
    bar = ActionBar()
    assert (bar.title_text.value, bar.detail_text.value) == (title, detail)
    assert bar.start_button.disabled is not ready


def test_wave_follows_the_analysis_and_can_be_stopped():
    add_tracks(5, liked=3)
    stopped = []
    bar = ActionBar(on_cancel=lambda: stopped.append(True))
    app_state.is_processing = app_state.is_analysing = app_state.is_cancellable = True
    bar.update_state()
    assert bar.wave.visible and bar.stop_button.visible
    assert not bar.start_button.visible and not bar.import_progress.visible

    def filled():
        return sum(b.bgcolor == ft.Colors.SECONDARY for b in bar.wave.controls)

    for done, expected in ((0, 0), (60, WAVE_BARS // 2), (120, WAVE_BARS)):
        bar.update_progress(done, 120)
        assert filled() == expected
    bar._handle_stop(None)
    assert stopped and bar.stop_button.disabled

    app_state.is_processing = app_state.is_analysing = app_state.is_cancellable = False
    bar.update_state()
    assert bar.start_button.visible and not bar.wave.visible
    assert filled() == 0


def test_import_cannot_be_stopped_and_blocks_adding_music():
    layout = MainLayout()
    app_state.is_processing = True
    layout.update_all()
    bar = layout.action_bar
    assert bar.visible and bar.import_progress.visible
    assert not bar.stop_button.visible and not bar.wave.visible
    assert layout.library_view._btn_folder.disabled and layout.header_bar.add_button.disabled


def test_settings_show_current_values():
    view = MainLayout().settings_view
    app_state.session.export_folder_path = "/playlists"
    app_state.session.theme_mode = "dark"
    for detected, text in ((None, "Recherche"), ("/vlc", "Trouvé"), ("", "Introuvable")):
        app_state.detected_vlc_path = detected
        view.refresh()
        assert view.vlc_text.value.startswith(text)
        assert not view.vlc_auto_button.visible
    assert view.export_text.value == "/playlists"
    assert view.theme_text.value == "Thème sombre"
    app_state.session.vlc_custom_path = "/mon/vlc"
    view.refresh()
    assert view.vlc_text.value == "/mon/vlc" and view.vlc_auto_button.visible
    view._handle_vlc_auto(None)
    assert app_state.session.vlc_custom_path == "" and not view.vlc_auto_button.visible


def test_result_lists_every_track():
    add_tracks(4)
    dialog = ResultDialog(count=4, folder_path="/a/b/c", playlist_paths=list(app_state.library.tracks))
    rows = dialog.content.content.controls
    assert [row.controls[1].value for row in rows] == ["0", "1", "2", "3"]
    assert "Enregistrée dans b/c" in dialog._summary_text.value


@pytest.mark.parametrize(
    "size, text",
    [(0, "0 Ko"), (850 * 1024, "850 Ko"), (int(8.5 * 1024**2), "8,5 Mo"), (74 * 1024**2, "74 Mo"), (2**31, "2,0 Go")],
)
def test_file_size_is_readable(size, text):
    assert Track(file_path="/m/a.mp3", file_size_bytes=size).formatted_size == text


def test_title_drops_only_the_extension():
    assert Track(file_path="/m/Artiste - Titre (feat. X).v2.mp3").title == "Artiste - Titre (feat. X).v2"


def test_menus_run_the_right_action():
    called = []

    def record(name):
        return lambda *args: called.append((name, *args))

    layout = MainLayout(on_pick_folder=record("dossier"), on_pick_files=record("fichiers"))
    for item in layout.header_bar.add_button.items:
        item.on_click()
    row = TrackItem(Track(file_path="/m/a.mp3"), on_explore=record("voir"), on_delete=record("retirer"))
    for item in row.content.controls[-1].items:
        item.on_click(None)
    assert called == [("dossier",), ("fichiers",), ("voir", "/m/a.mp3"), ("retirer", "/m/a.mp3")]
