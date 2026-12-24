"""
tests/test_session_persistence.py
---------------------------------
La bibliothèque, les likes et les réglages doivent survivre à un redémarrage,
et une sauvegarde abîmée ne doit jamais être écrasée silencieusement.
"""

import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from core.state import AppState
from domain.track import Track
from repositories.session_repository import SessionRepository


def _filled_state() -> AppState:
    state = AppState()
    for name, liked in (("Été.mp3", True), ("b.flac", False)):
        path = f"C:/Musique/{name}"
        state.library.tracks[path] = Track(file_path=path, file_hash="h" + name, file_size_bytes=42, is_liked=liked)
    state.library.folder_paths.append("C:/Musique")
    state.session.lambda_mmr = 0.35
    state.session.theme_mode = "light"
    state.session.vlc_custom_path = "D:/vlc.exe"
    state.session.search_query = "temporaire"
    return state


def test_state_survives_restart(tmp_path):
    path = tmp_path / "library.json"
    original = _filled_state()
    assert SessionRepository(original, path).save_if_changed()

    restored = AppState()
    repo = SessionRepository(restored, path)
    repo.load()

    assert restored.library.tracks == original.library.tracks
    assert restored.library.folder_paths == ["C:/Musique"]
    assert restored.session.to_dict() == original.session.to_dict()
    assert restored.session.search_query == ""
    assert not repo.save_if_changed(), "Aucune écriture si rien n'a changé"

    restored.library.tracks["C:/Musique/b.flac"].is_liked = True
    assert repo.save_if_changed()


def test_first_launch_without_file(tmp_path):
    state = AppState()
    SessionRepository(state, tmp_path / "library.json").load()
    assert state.library.tracks == {}


@pytest.mark.parametrize("content", [b"{tronqu", b"[]", b'{"tracks": [{}]}', b'{"tracks": 3}', b"\xff\xfe\x00"])
def test_corrupted_file_is_set_aside(tmp_path, content):
    path = tmp_path / "library.json"
    path.write_bytes(content)
    state = AppState()
    repo = SessionRepository(state, path)
    repo.load()

    assert state.library.tracks == {}
    assert (tmp_path / "library.corrompu.json").read_bytes() == content
    assert repo.save_if_changed()


def test_unreadable_file_is_never_overwritten(tmp_path, monkeypatch):
    path = tmp_path / "library.json"
    SessionRepository(_filled_state(), path).save_if_changed()
    before = path.read_bytes()

    def denied(*_a, **_k):
        raise PermissionError("verrouillé")

    repo = SessionRepository(AppState(), path)
    with monkeypatch.context() as m:
        m.setattr(Path, "read_text", denied)
        repo.load()

    assert not repo.save_if_changed()
    assert path.read_bytes() == before


def test_failed_write_keeps_previous_save_then_retries(tmp_path, monkeypatch):
    path = tmp_path / "library.json"
    state = _filled_state()
    repo = SessionRepository(state, path)
    repo.save_if_changed()
    before = path.read_bytes()

    state.library.clear()
    with monkeypatch.context() as m:
        m.setattr(os, "replace", lambda *_a: (_ for _ in ()).throw(PermissionError("antivirus")))
        assert not repo.save_if_changed()
    assert path.read_bytes() == before

    assert repo.save_if_changed()
    assert json.loads(path.read_text(encoding="utf-8"))["tracks"] == []


def test_invalid_settings_are_ignored():
    state = AppState()
    state.session.restore({"lambda_mmr": 7, "theme_mode": "rose", "window_width": 10, "vlc_custom_path": None})
    assert state.session.lambda_mmr == 1.0
    assert state.session.theme_mode == "system"
    assert state.session.window_width == 850
    assert state.session.vlc_custom_path == ""


def test_missing_file_does_not_break_the_playlist(monkeypatch):
    """Un morceau restauré mais supprimé du disque est écarté au lieu de faire échouer la playlist."""
    import extraction

    vectors = {p: np.eye(200, dtype=np.float32)[i] for i, p in enumerate("abc")}
    monkeypatch.setattr(extraction, "process_files_batch", lambda *_a, **_k: vectors)
    playlist = extraction.recommend_playlist({"a": True, "b": False, "c": False, "absent": False}, None, None)
    assert sorted(playlist) == ["a", "b", "c"]


def test_export_fallback_keeps_user_folder(tmp_path, monkeypatch):
    from core.state import app_state
    from services import playlist_export_service as module

    blocker = tmp_path / "fichier"
    blocker.write_text("x")
    wanted = str(blocker / "impossible")
    monkeypatch.setattr(app_state, "session", SimpleNamespace(**vars(app_state.session)))
    app_state.session.export_folder_path = wanted
    app_state.session.get_effective_export_folder = lambda: wanted
    monkeypatch.setattr(module, "get_default_playlist_dir", lambda: tmp_path / "defaut")

    result = module.PlaylistExportService().export_playlist([str(tmp_path / "a.mp3")], persist_as_default=True)

    assert result.success and result.folder_path == str(tmp_path / "defaut")
    assert app_state.session.export_folder_path == wanted
