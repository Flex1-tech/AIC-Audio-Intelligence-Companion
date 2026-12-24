"""
tools/fetch_ffmpeg.py
---------------------
Place FFmpeg dans vendor/ffmpeg/ pour qu'il soit livré avec l'application.

Variante LGPL (BtbN/FFmpeg-Builds), version figée et contrôlée par empreinte SHA-256.
Elle reste un programme séparé, appelé en ligne de commande : AIC n'est lié à aucune de ses bibliothèques.

Utilisation : python tools/fetch_ffmpeg.py
"""

from __future__ import annotations

import hashlib
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

RELEASE = "autobuild-2026-11-30-12-45"
BASE_URL = f"https://github.com/BtbN/FFmpeg-Builds/releases/download/{RELEASE}"
ARCHIVES = {
    "win32": (
        "ffmpeg-n8.1.3-1018-g945159fc5b-win64-lgpl-shared-8.1.zip",
        "ee25bbe9f737686b2184ff119cada3f3db3371e73d9a5839c63feaee84537d4e",
    ),
    "linux": (
        "ffmpeg-n8.1.3-1018-g945159fc5b-linux64-lgpl-shared-8.1.tar.xz",
        "179ac9ed630bb93420b17fd21a4c790cf32e10e6a171ea40decff096d103f727",
    ),
}
DESTINATION = pathlib.Path(__file__).resolve().parent.parent / "vendor" / "ffmpeg"

_WANTED = re.compile(r"^(bin/(ffmpeg|ffprobe)(\.exe)?|bin/[^/]+\.dll|lib/lib[^/]+\.so\.\d+|LICENSE[^/]*)$")


def check_sha256(archive: pathlib.Path, expected: str) -> None:
    with open(archive, "rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if actual != expected:
        raise SystemExit(f"Empreinte inattendue pour {archive.name} : {actual}")


def _members(archive: pathlib.Path):
    """Produit (chemin sans le dossier racine, flux) pour les seuls fichiers utiles à AIC."""
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                relative = name.partition("/")[2]
                if _WANTED.match(relative):
                    with z.open(name) as f:
                        yield relative, f
    else:
        with tarfile.open(archive) as t:
            for member in t.getmembers():
                relative = member.name.partition("/")[2]
                if _WANTED.match(relative):
                    # extractfile() suit les liens symboliques, qu'un zip d'application ne conserverait pas.
                    yield relative, t.extractfile(member)


def install(archive: pathlib.Path, destination: pathlib.Path) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    for relative, source in _members(archive):
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "wb") as f:
            shutil.copyfileobj(source, f)
        if relative.startswith("bin/"):
            target.chmod(0o755)


def main() -> None:
    if sys.platform not in ARCHIVES:
        print(f"Aucun FFmpeg fourni pour {sys.platform} : celui du système sera utilisé.")
        return
    name, sha256 = ARCHIVES[sys.platform]
    with tempfile.TemporaryDirectory() as tmp:
        archive = pathlib.Path(tmp) / name
        print(f"Téléchargement de {name}")
        urllib.request.urlretrieve(f"{BASE_URL}/{name}", archive)
        check_sha256(archive, sha256)
        install(archive, DESTINATION)
    suffix = ".exe" if sys.platform == "win32" else ""
    for tool in ("ffmpeg", "ffprobe"):
        out = subprocess.run(
            [str(DESTINATION / "bin" / f"{tool}{suffix}"), "-version"], check=True, capture_output=True, text=True
        ).stdout
        if "--enable-gpl" in out or "--enable-nonfree" in out:
            raise SystemExit(f"{tool} n'est pas une version LGPL")
        print(out.splitlines()[0])


if __name__ == "__main__":
    main()
