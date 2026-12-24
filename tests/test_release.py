"""
tests/test_release.py
---------------------
Ce qui part dans l'application livrée : contenu, versions, licences et autotest.
"""

import pathlib
import re
import shutil
import subprocess
import sys
import tomllib

import pytest

from core.version import __version__

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import release  # noqa: E402

PYPROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
needs_uv = pytest.mark.skipif(shutil.which("uv") is None, reason="uv absent")


def test_displayed_version_matches_the_package():
    assert __version__ == PYPROJECT["project"]["version"]


def test_every_project_file_is_either_shipped_or_excluded():
    tracked = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True
    ).stdout.splitlines()
    top_level = {path.split("/")[0] for path in tracked}
    excluded = set(PYPROJECT["tool"]["flet"]["app"]["exclude"])
    unknown = {
        n
        for n in top_level - excluded
        if n not in release.APP_ENTRIES and n.removesuffix(".py") not in release.APP_ENTRIES
    }
    assert unknown == set()
    assert ".venv" in excluded and not excluded & release.APP_ENTRIES


@needs_uv
def test_pin_uses_the_locked_versions(tmp_path):
    copy = tmp_path / "pyproject.toml"
    shutil.copy(ROOT / "pyproject.toml", copy)
    release.pin(copy)
    pinned = tomllib.loads(copy.read_text(encoding="utf-8"))
    dependencies = pinned["project"].pop("dependencies")
    assert all(re.fullmatch(r"[\w.-]+==[\w.]+", d) for d in dependencies)
    direct = {re.split(r"[<>=]", d)[0] for d in PYPROJECT["project"]["dependencies"]}
    assert direct <= {d.split("==")[0] for d in dependencies} and len(dependencies) > len(direct)
    original = {**PYPROJECT, "project": {k: v for k, v in PYPROJECT["project"].items() if k != "dependencies"}}
    assert pinned == original


@needs_uv
def test_every_shipped_library_has_its_licence_listed():
    listed = set(re.findall(r"^\| ([\w.-]+) \| \S", release.NOTICES.read_text(encoding="utf-8"), re.MULTILINE))
    assert {r.name for r in release.locked_requirements()} <= listed


def _bundle(tmp_path):
    app = tmp_path / "app"
    for name in ("main.pyc", "LICENSE", "THIRD_PARTY_NOTICES.md", "assets/msd-musicnn-1.onnx"):
        (app / name).parent.mkdir(parents=True, exist_ok=True)
        (app / name).touch()
    for name in ("bin/ffmpeg", "bin/ffprobe", "bin/ffmpeg.exe", "bin/ffprobe.exe", "LICENSE.txt"):
        (app / "vendor/ffmpeg" / name).parent.mkdir(parents=True, exist_ok=True)
        (app / "vendor/ffmpeg" / name).touch()
    (tmp_path / "site-packages" / "flet").mkdir(parents=True)
    (tmp_path / "site-packages" / "librosa" / "core").mkdir(parents=True)
    (tmp_path / "site-packages" / "librosa" / "core" / "notation.py").touch()
    dist = tmp_path / "site-packages" / "flet-1.0.dist-info"
    dist.mkdir()
    (dist / "METADATA").write_text("Metadata-Version: 2.1\nName: flet\nVersion: 1.0\n")
    return app


@pytest.mark.parametrize(
    "locked, extra, expected",
    [
        ("flet==1.0", None, None),
        ("flet==1.0", ".venv", ".venv"),
        ("flet==1.0", "tests", "tests"),
        ("flet==2.0", None, "version livrée 1.0"),
    ],
)
def test_verify_rejects_wrong_content(tmp_path, monkeypatch, capsys, locked, extra, expected):
    app = _bundle(tmp_path)
    monkeypatch.setattr(release, "runtime_requirements", lambda: [release.Requirement(locked)])
    monkeypatch.setattr(release, "missing_native_files", lambda _s: [])
    if extra:
        (app / extra).mkdir()
    if expected is None:
        release.verify(tmp_path)
    else:
        with pytest.raises(SystemExit):
            release.verify(tmp_path)
        assert expected in capsys.readouterr().out


def test_libraries_keep_their_sources_and_get_precompiled(tmp_path, monkeypatch, capsys):
    _bundle(tmp_path)
    monkeypatch.setattr(release, "runtime_requirements", lambda: [release.Requirement("flet==1.0")])
    monkeypatch.setattr(release, "missing_native_files", lambda _s: [])
    core = tmp_path / "site-packages" / "librosa" / "core"
    release.complete(tmp_path)
    assert (core / "notation.py").exists() and list(core.glob("__pycache__/notation.*.pyc"))

    (core / "notation.py").unlink()
    with pytest.raises(SystemExit):
        release.verify(tmp_path)
    assert "Numba" in capsys.readouterr().out
    assert PYPROJECT["tool"]["flet"]["compile"]["packages"] is False


def test_uninstall_never_wipes_the_install_folder():
    script = (ROOT / "installer" / "AIC.iss").read_text(encoding="utf-8")
    assert not re.search(r"^\[UninstallDelete\]", script, re.MULTILINE)
    # Sinon l'ordre d'effacement enregistré par la v2.1.0 survit à la mise à jour.
    assert re.search(r"^UninstallLogMode=overwrite", script, re.MULTILINE)


def test_release_notes_exist_for_this_version():
    assert (ROOT / f"RELEASE_NOTES_v{__version__}.md").is_file()


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg absent")
def test_self_test_analyses_a_real_sound():
    from utils.self_test import run_self_test

    report = run_self_test()
    assert report["ok"], report.get("error")
