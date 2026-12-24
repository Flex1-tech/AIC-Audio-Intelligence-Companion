"""
tests/test_engine_load.py
-------------------------
L'analyse doit pouvoir être arrêtée, signaler sa progression, rester légère,
et laisser une trace de ses erreurs dans le journal.
"""

import logging
import os
import subprocess
import sys
import threading
import zipfile

import numpy as np
import pytest

import extraction
from core.state import AppState, app_state
from utils import audio_utils
from utils.process_utils import analysis_thread_count, background_priority


class FakeTable:
    def __init__(self):
        self.batches = []

    def add(self, rows):
        self.batches.append(list(rows))

    def list_indices(self):
        return []

    def __len__(self):
        return self.saved

    @property
    def saved(self):
        return sum(map(len, self.batches))


@pytest.fixture
def tracks(tmp_path, monkeypatch):
    paths = []
    for i in range(30):
        f = tmp_path / f"{i}.mp3"
        f.write_bytes(b"x" * (i + 1))
        paths.append(str(f))
    monkeypatch.setattr(extraction, "get_existing_embeddings", lambda *_a: {})
    vector = np.ones(200, np.float32), np.ones(50, np.float32)
    monkeypatch.setattr(extraction, "compute_embedding", lambda *_a: vector)
    return dict.fromkeys(paths, False)


def test_progress_reports_every_track(tracks):
    seen = []
    extraction.process_files_batch(tracks, None, FakeTable(), on_progress=lambda *a: seen.append(a))
    assert seen == [(i, 30) for i in range(31)]


@pytest.mark.parametrize("stop_after", [3, 27, 30])
def test_cancel_keeps_finished_analyses(tracks, stop_after):
    table, seen = FakeTable(), []
    analyze = extraction.compute_embedding

    def counted(*args):
        seen.append(args[0])
        return analyze(*args)

    extraction.compute_embedding = counted
    try:
        with pytest.raises(extraction.AnalysisCancelled) as stopped:
            extraction.process_files_batch(tracks, None, table, should_stop=lambda: len(seen) >= stop_after)
    finally:
        extraction.compute_embedding = analyze
    assert stopped.value.analyzed == stop_after == len(seen) == table.saved


def test_one_broken_file_does_not_stop_the_others(tracks, monkeypatch, caplog):
    analyze, broken = extraction.compute_embedding, list(tracks)[4]

    def compute(path, session):
        if path == broken:
            raise ValueError("fichier piégé")
        return analyze(path, session)

    monkeypatch.setattr(extraction, "compute_embedding", compute)
    with caplog.at_level(logging.WARNING, logger="AIC"):
        vectors = extraction.process_files_batch(tracks, None, FakeTable())
    assert len(vectors) == 29 and broken not in vectors
    assert broken in caplog.text and "fichier piégé" in caplog.text


def test_missing_ffmpeg_is_explained(tracks, monkeypatch, tmp_path):
    monkeypatch.undo()
    monkeypatch.setattr(extraction, "get_existing_embeddings", lambda *_a: {})
    monkeypatch.setattr(extraction, "find_media_tool", lambda _n: str(tmp_path / "absent"))
    with pytest.raises(audio_utils.FFmpegMissingError, match="FFmpeg est introuvable"):
        extraction.process_files_batch(tracks, None, FakeTable())


def test_bundled_ffmpeg_comes_first(monkeypatch, tmp_path):
    monkeypatch.setattr(audio_utils, "VENDORED_FFMPEG_DIR", tmp_path)
    monkeypatch.setattr(audio_utils, "which", lambda name: f"systeme/{name}")
    assert audio_utils.find_media_tool("ffmpeg") == "systeme/ffmpeg"
    bundled = tmp_path / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")
    bundled.write_bytes(b"")
    assert audio_utils.find_media_tool("ffmpeg") == str(bundled)
    assert os.access(bundled, os.X_OK)


def test_homebrew_ffmpeg_is_found_from_the_finder(monkeypatch, tmp_path):
    monkeypatch.setattr(audio_utils, "VENDORED_FFMPEG_DIR", tmp_path)
    monkeypatch.setattr(audio_utils, "which", lambda name, path=None: f"brew/{name}" if path else None)
    monkeypatch.setattr(audio_utils.sys, "platform", "darwin")
    assert audio_utils.find_media_tool("ffmpeg") == "brew/ffmpeg"
    monkeypatch.setattr(audio_utils.sys, "platform", "linux")
    assert audio_utils.find_media_tool("ffmpeg") is None


def test_fetch_ffmpeg_keeps_only_useful_files(tmp_path):
    sys.path.insert(0, str(extraction.Path(extraction.__file__).parent / "tools"))
    try:
        import fetch_ffmpeg
    finally:
        sys.path.pop(0)
    archive, dest = tmp_path / "a.zip", tmp_path / "vendor"
    with zipfile.ZipFile(archive, "w") as z:
        for name in ("bin/ffmpeg.exe", "bin/ffplay.exe", "bin/avcodec-62.dll", "LICENSE.txt", "doc/x.html"):
            z.writestr(f"racine/{name}", name)
        z.writestr("racine/../../evasion.dll", "non")
    fetch_ffmpeg.install(archive, dest)
    found = {p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()}
    assert found == {"bin/ffmpeg.exe", "bin/avcodec-62.dll", "LICENSE.txt"}
    with pytest.raises(SystemExit):
        fetch_ffmpeg.check_sha256(archive, "0" * 64)


def test_services_share_one_model():
    from services.ai_engine_service import AIEngineService
    from services.playlist_service import PlaylistService

    assert AIEngineService().provider is PlaylistService(repository=object()).provider


def _priority() -> int:
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        return ctypes.windll.kernel32.GetPriorityClass(ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess()))
    return os.getpriority(os.PRIO_PROCESS, threading.get_native_id())


@pytest.mark.skipif(sys.platform == "darwin", reason="priorité non modifiée sous macOS")
def test_priority_is_lowered_then_restored():
    results = {}

    def run():
        results["avant"] = _priority()
        with pytest.raises(KeyError), background_priority():
            results["pendant"] = _priority()
            raise KeyError
        results["apres"] = _priority()

    thread = threading.Thread(target=run)
    thread.start()
    thread.join()
    assert results["pendant"] != results["avant"]
    if sys.platform == "win32":
        assert results["apres"] == results["avant"]


def test_analysis_leaves_cores_available():
    assert 1 <= analysis_thread_count() <= 4


def test_error_actions_reach_the_log(caplog):
    with caplog.at_level(logging.INFO, logger="AIC"):
        AppState().log_action("RECOMMENDATION_ERROR", "panne de test")
    record = caplog.records[-1]
    assert record.name.startswith("AIC.") and record.levelno == logging.ERROR and "panne de test" in record.message


def test_no_logger_outside_the_app_log():
    files = subprocess.run(["git", "ls-files", "*.py"], capture_output=True, text=True).stdout.split()
    root = extraction.Path(extraction.__file__).parent
    lost = [
        f for f in files if not f.startswith(("tests/", "tools/")) and 'getLogger("aic' in (root / f).read_text("utf-8")
    ]
    assert lost == []


class FakeService:
    def __init__(self, action):
        self.generate_recommendations = action


@pytest.fixture
def ready_library(monkeypatch):
    from domain.track import Track

    tracks = {str(i): Track(file_path=str(i), is_liked=True) for i in range(3)}
    monkeypatch.setattr(app_state.library, "tracks", tracks)
    yield
    app_state.is_processing = app_state.is_cancellable = False


def test_controller_cancel_releases_the_app(ready_library):
    from controllers.recommendation_controller import RecommendationController

    started, finished, got = threading.Event(), threading.Event(), []

    def generate(lambda_mmr, on_progress, should_stop):
        on_progress(7, 10)
        got.append(app_state.processing_status_message)
        started.set()
        while not should_stop():
            finished.wait(0.01)
        raise extraction.AnalysisCancelled(7)

    controller = RecommendationController(FakeService(generate))
    controller.run_recommendation_async(on_cancelled=lambda n: (got.append(n), finished.set()))
    assert started.wait(5) and app_state.is_cancellable
    controller.cancel_recommendation()
    assert finished.wait(5)
    assert got == ["Analyse : 7 sur 10", 7]
    assert not app_state.is_processing and not app_state.is_cancellable


def test_failed_import_does_not_lock_the_app():
    from controllers.library_controller import LibraryController

    class Broken:
        def validate_file_paths(self, _paths):
            raise OSError("disque débranché")

    errors, done = [], threading.Event()
    controller = LibraryController(Broken(), library_service=object())
    controller.import_files_async(["a.mp3"], on_error=lambda e: (errors.append(e), done.set()))
    assert done.wait(5)
    assert errors == ["disque débranché"] and not app_state.is_processing


def test_interface_is_rebuilt_only_once(ready_library, monkeypatch):
    from controllers.library_controller import LibraryController

    class Validation:
        def validate_file_paths(self, _paths):
            return [], 0

    rebuilds, done = [], threading.Event()
    monkeypatch.setattr(app_state, "_listeners", [lambda: rebuilds.append(app_state.is_processing)])
    controller = LibraryController(Validation(), library_service=object())
    for action in (lambda: controller.toggle_like("0"), lambda: controller.remove_track("1"), controller.reset_library):
        rebuilds.clear()
        action()
        assert len(rebuilds) == 1

    rebuilds.clear()
    controller.import_files_async(["a.mp3"], on_complete=lambda *_a: done.set())
    assert done.wait(5)
    assert rebuilds == [True, False]  # début, puis fin de l'import


def test_analysed_count_is_right_after_a_cancel(ready_library, monkeypatch):
    from types import SimpleNamespace

    from services.playlist_service import PlaylistService

    def stopped(**_kwargs):
        raise extraction.AnalysisCancelled(7)

    monkeypatch.setattr(extraction, "recommend_playlist", stopped)
    monkeypatch.setattr(app_state, "total_embeddings_in_db", 0)
    service = PlaylistService(
        provider=SimpleNamespace(get_session=lambda: None),
        repository=SimpleNamespace(get_table=lambda: None, count_rows=lambda: 7),
    )
    with pytest.raises(extraction.AnalysisCancelled):
        service.generate_recommendations()
    assert app_state.total_embeddings_in_db == 7
