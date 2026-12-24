"""
tests/test_numba_cache.py
-------------------------
Un cache Numba abîmé fait planter Python à chaque analyse : l'application doit s'en remettre seule,
sans perdre le cache quand tout va bien. Chaque lancement est un vrai processus, sur un dossier temporaire.
"""

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import extraction
from utils import numba_cache

ROOT = Path(__file__).resolve().parent.parent
LAUNCH = "import os; from utils import numba_cache as nc; nc.configure_numba_cache(); "
SHOW = "print(os.environ['NUMBA_CACHE_DIR'], flush=True); "
FILL = "open(os.path.join(os.environ['NUMBA_CACHE_DIR'], 'f.nbc'), 'w').close(); "
ANALYSE = "nc.mark_analysis_started(); nc.mark_analysis_succeeded(); "


@pytest.fixture
def env(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "NUMBA_CACHE_DIR"}
    return env | {k: str(tmp_path) for k in ("LOCALAPPDATA", "XDG_CACHE_HOME", "HOME")}


def start(env, code):
    process = subprocess.Popen(
        [sys.executable, "-c", LAUNCH + SHOW + code],
        cwd=ROOT,
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    return process, Path(process.stdout.readline().strip())


def launch(env, code=""):
    process, cache = start(env, code)
    process.communicate(timeout=30)
    return cache


def test_cache_is_emptied_after_an_interrupted_analysis(env):
    process, cache = start(env, FILL + "nc.mark_analysis_started(); print('prêt', flush=True); input()")
    process.stdout.readline()
    process.kill()
    process.communicate()
    assert (cache / "f.nbc").exists()
    neighbour = cache.parent / "autre.txt"
    neighbour.touch()

    assert launch(env) == cache
    assert cache.is_dir() and not list(cache.iterdir())
    assert neighbour.exists()

    # Le vidage n'a lieu qu'une fois : le cache reconstruit est ensuite conservé.
    launch(env, FILL + ANALYSE)
    launch(env)
    assert (cache / "f.nbc").exists()


@pytest.mark.parametrize("code", [ANALYSE, ""], ids=["analyse réussie", "sans analyse"])
def test_cache_is_reused_after_a_normal_session(env, code):
    cache = launch(env, FILL + code)
    assert launch(env) == cache
    assert (cache / "f.nbc").exists()


def test_second_instance_never_touches_the_cache_in_use(env):
    first, cache = start(env, FILL + "nc.mark_analysis_started(); print('prêt', flush=True); input()")
    try:
        first.stdout.readline()
        other = launch(env, FILL + ANALYSE)
        assert other != cache and not other.exists()  # Temporaire, supprimé à la fermeture
        assert (cache / "f.nbc").exists()
    finally:
        first.kill()
        first.communicate()
    # Le marqueur du premier n'a pas été effacé par le second.
    launch(env)
    assert not (cache / "f.nbc").exists()


def test_cache_depends_on_app_and_library_versions(monkeypatch):
    key = numba_cache._version_key()
    assert key == numba_cache._version_key()
    with monkeypatch.context() as m:
        m.setattr(numba_cache, "__version__", "99.0")
        assert numba_cache._version_key() != key
    monkeypatch.setattr(numba_cache.importlib.metadata, "version", lambda name: "99.0")
    assert numba_cache._version_key() != key


def test_folder_chosen_by_the_user_is_left_alone(env, tmp_path):
    chosen = tmp_path / "choisi"
    chosen.mkdir()
    env["NUMBA_CACHE_DIR"] = str(chosen)
    assert launch(env, FILL + "nc.mark_analysis_started()") == chosen
    launch(env)
    assert [p.name for p in tmp_path.rglob("*")] == ["choisi", "f.nbc"]


def test_analysis_keeps_the_marker_until_it_succeeds(monkeypatch, tmp_path):
    marker = tmp_path / "marqueur"
    sound = tmp_path / "son.wav"
    sound.touch()
    monkeypatch.setattr(numba_cache, "_marker", marker)
    monkeypatch.setattr(extraction, "load_audio", lambda *_a, **_k: np.ones(16000, dtype=np.float32))

    def broken(*_a, **_k):
        assert marker.exists()
        raise ValueError("cache illisible")

    monkeypatch.setattr(extraction, "extract_representative_batch", broken)
    with pytest.raises(ValueError):
        extraction.compute_embedding(str(sound), None)
    assert marker.exists()

    class Session:
        def get_inputs(self):
            return [type("Node", (), {"name": "entrée"})]

        def get_outputs(self):
            return [type("Node", (), {"name": "tags"}), type("Node", (), {"name": "vecteur"})]

        def run(self, _names, inputs):
            n = len(inputs["entrée"])
            return np.ones((n, 50), dtype=np.float32), np.ones((n, 200), dtype=np.float32)

    monkeypatch.setattr(extraction, "extract_representative_batch", lambda *_a, **_k: np.ones((1, 16000)))
    monkeypatch.setattr(extraction, "audio_to_musicnn_batch", lambda *_a, **_k: np.ones((2, 187, 96)))
    assert extraction.compute_embedding(str(sound), Session()) is not None
    assert not marker.exists()
