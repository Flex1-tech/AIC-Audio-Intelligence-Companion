"""
tests/test_track_list.py
------------------------
La liste ne crée que les lignes proches de l'écran : elle doit toujours montrer les bons morceaux,
sans trou, et un like ne doit pas reconstruire la bibliothèque.
"""

import random
from types import SimpleNamespace

import flet as ft
import pytest

from core.state import app_state
from domain.track import Track
from ui.components.track_list import TrackList
from ui.views.library_view import LibraryView

PITCH = TrackList.ROW_PITCH


def make_tracks(count):
    return [Track(file_path=f"/musique/{i}.mp3", is_liked=i % 7 == 0) for i in range(count)]


def make_list(tracks, viewport=345.0):
    track_list = TrackList(empty_state=ft.Text("vide"))
    track_list._viewport = viewport
    track_list.set_tracks(tracks)
    return track_list


def assert_screen_is_right(track_list):
    """Chaque ligne visible montre le bon morceau, à la bonne place."""
    tracks, offset = track_list._tracks, track_list._offset
    rows = {row.top // PITCH: row for row in track_list._stack.controls}
    assert len(rows) == len(track_list._stack.controls)
    last = min(len(tracks) - 1, int((offset + track_list._viewport) // PITCH))
    for index in range(int(offset // PITCH), last + 1):
        assert rows[index].track is tracks[index], f"ligne {index}, position {offset}"
        assert rows[index]._name_text.value == tracks[index].title


@pytest.mark.parametrize("count", [0, 1, 5, 24, 25, 26, 27, 30, 1685])
def test_every_scroll_position_shows_the_right_tracks(count):
    track_list = make_list(make_tracks(count))
    end = max(0.0, count * PITCH - track_list._viewport)
    rng = random.Random(count)
    offset = 0.0
    for step in range(400):
        # Petits pas, grands sauts, et retours exacts au début et à la fin
        jump = [offset + rng.uniform(-400, 400), rng.uniform(0, end), 0.0, end][
            rng.choices(range(4), [80, 12, 4, 4])[0]
        ]
        offset = max(0.0, min(end, jump))
        track_list._handle_scroll(SimpleNamespace(pixels=offset))
        assert_screen_is_right(track_list)


def test_only_a_few_rows_exist_for_a_large_library():
    assert len(make_list(make_tracks(5000))._stack.controls) < 40


def test_rows_already_on_screen_are_not_replaced_while_scrolling():
    track_list = make_list(make_tracks(1000))
    track_list._handle_scroll(SimpleNamespace(pixels=100 * PITCH))
    before = {row.track.file_path: row for row in track_list._stack.controls}
    track_list._handle_scroll(SimpleNamespace(pixels=106 * PITCH))
    after = {row.track.file_path: row for row in track_list._stack.controls}
    common = before.keys() & after.keys()
    assert len(common) >= 15
    assert all(before[path] is after[path] for path in common)


def test_position_is_kept_after_a_removal_and_clamped_at_the_end():
    tracks = make_tracks(200)
    track_list = make_list(tracks)
    track_list._handle_scroll(SimpleNamespace(pixels=50 * PITCH))
    track_list.set_tracks(tracks[:-1])
    assert track_list._offset == 50 * PITCH
    assert_screen_is_right(track_list)
    track_list.set_tracks(tracks[:10])
    assert_screen_is_right(track_list)
    track_list.set_tracks(tracks, from_top=True)
    assert track_list._offset == 0
    assert_screen_is_right(track_list)


def test_enlarging_the_window_adds_rows():
    track_list = make_list(make_tracks(500))
    track_list._stack.update = lambda: None
    track_list._handle_size_change(SimpleNamespace(height=1800.0))
    assert_screen_is_right(track_list)


@pytest.fixture
def view(monkeypatch):
    monkeypatch.setattr(app_state.library, "tracks", {t.file_path: t for t in make_tracks(300)})
    monkeypatch.setattr(app_state.session, "search_query", "")
    monkeypatch.setattr(app_state.session, "filter_liked_only", False)
    view = LibraryView()
    view.refresh_tracks()
    return view


def test_like_updates_the_row_without_creating_controls(view):
    rows = list(view.track_list._stack.controls)
    track = rows[3].track
    track.is_liked = not track.is_liked
    view.refresh_tracks()
    assert view.track_list._stack.controls == rows
    assert rows[3].like_button.icon == (ft.Icons.FAVORITE if track.is_liked else ft.Icons.FAVORITE_BORDER)


def test_search_and_filter_restart_from_the_top(view):
    view.track_list._handle_scroll(SimpleNamespace(pixels=100 * PITCH))
    app_state.session.search_query = "12"
    view.refresh_tracks()
    assert view.track_list._offset == 0
    assert all("12" in t.file_name for t in view.track_list._tracks)
    app_state.session.search_query = ""
    app_state.session.filter_liked_only = True
    view.refresh_tracks()
    assert [t.is_liked for t in view.track_list._tracks] == [True] * 43


def test_empty_library_shows_the_welcome_screen(view):
    assert view.library.visible and not view.welcome.visible
    app_state.library.tracks.clear()
    view.refresh_tracks()
    assert view.welcome.visible and not view.library.visible


def test_a_search_without_result_says_so(view):
    app_state.session.search_query = "introuvable"
    view.refresh_tracks()
    assert view.library.visible
    assert view.track_list.controls == [view.no_match]


def test_filters_show_counts_and_the_active_one(view):
    assert (view.all_chip.label.value, view.liked_chip.label.value) == ("Tous · 300", "Aimés · 43")
    view.liked_chip.on_select(None)
    assert (view.all_chip.selected, view.liked_chip.selected) == (False, True)
    view.liked_chip.on_select(None)  # Un second clic ne retire pas le filtre
    assert (view.all_chip.selected, view.liked_chip.selected) == (False, True)
