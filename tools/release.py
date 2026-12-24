"""
tools/release.py
----------------
Outils de construction et de publication, appelés par .github/workflows/build-desktop.yml.

  pin                 fige les dépendances de pyproject.toml sur uv.lock (flet build ne lit pas uv.lock)
  notices             met à jour la liste des bibliothèques de THIRD_PARTY_NOTICES.md
  complete DOSSIER    ajoute les fichiers natifs oubliés par flet build et précompile les bibliothèques
  verify DOSSIER      vérifie le contenu de l'application construite
  selftest PROGRAMME  lance l'application construite et lui fait analyser un son
"""

from __future__ import annotations

import argparse
import compileall
import importlib.metadata
import json
import os
import pathlib
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = pathlib.Path(__file__).resolve().parent.parent
NOTICES = ROOT / "THIRD_PARTY_NOTICES.md"
NATIVE = (".dll", ".pyd", ".so")
# Seuls éléments du projet qui ont leur place dans l'application livrée (sans extension pour les modules).
APP_ENTRIES = {
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "assets",
    "controllers",
    "core",
    "domain",
    "extraction",
    "main",
    "providers",
    "repositories",
    "schema",
    "services",
    "ui",
    "utils",
    "vendor",
}


def locked_requirements() -> list[Requirement]:
    """Dépendances de l'application, versions exactes de uv.lock, toutes plateformes confondues."""
    command = "uv export --frozen --no-dev --no-emit-project --no-hashes --no-annotate --no-header --quiet"
    out = subprocess.run(command.split(), cwd=ROOT, check=True, capture_output=True, text=True).stdout
    return [Requirement(line) for line in out.splitlines() if line.strip() and not line.startswith("#")]


def runtime_requirements() -> list[Requirement]:
    return [r for r in locked_requirements() if r.marker is None or r.marker.evaluate()]


def pin(pyproject: pathlib.Path = ROOT / "pyproject.toml") -> None:
    pinned = "".join(f'    "{r.name}{r.specifier}",\n' for r in runtime_requirements())
    text, count = re.subn(
        r"^dependencies = \[\n.*?^\]\n",
        lambda _m: f"dependencies = [\n{pinned}]\n",
        pyproject.read_text(encoding="utf-8"),
        flags=re.MULTILINE | re.DOTALL,
    )
    if count != 1:
        raise SystemExit("Liste des dépendances introuvable dans pyproject.toml")
    pyproject.write_text(text, encoding="utf-8")
    print(pinned)


def _license_of(name: str) -> str:
    meta = importlib.metadata.metadata(name)
    classifiers = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    text = meta.get("License-Expression") or ", ".join(classifiers) or (meta.get("License") or "").splitlines()[0]
    return text.strip()


def notices() -> None:
    rows = []
    for r in sorted(locked_requirements(), key=lambda r: canonicalize_name(r.name)):
        try:
            rows.append(f"| {r.name} | {_license_of(r.name)} |\n")
        except importlib.metadata.PackageNotFoundError:
            print(f"Absent de cet environnement, à compléter à la main : {r.name} ({r.marker})")
    text = NOTICES.read_text(encoding="utf-8")
    start, end = "<!-- bibliotheques:debut -->\n", "<!-- bibliotheques:fin -->"
    head, tail = text.split(start)[0], text.split(end)[1]
    table = "| Bibliothèque | Licence |\n|---|---|\n" + "".join(rows)
    NOTICES.write_text(f"{head}{start}\n{table}\n{end}{tail}", encoding="utf-8", newline="\n")


def find_site_packages(bundle: pathlib.Path) -> pathlib.Path:
    found = [p.parent for p in bundle.rglob("flet") if p.is_dir() and p.parent.name == "site-packages"]
    if len(found) != 1:
        raise SystemExit(f"::error::Un seul dossier site-packages attendu, trouvé : {[str(p) for p in found]}")
    return found[0]


def find_app(bundle: pathlib.Path) -> pathlib.Path:
    found = [p.parent.parent for p in bundle.rglob("msd-musicnn-1.onnx") if p.parent.name == "assets"]
    found = [p for p in found if any(p.glob("main.py*"))]
    if len(found) != 1:
        raise SystemExit(f"::error::Un seul dossier d'application attendu, trouvé : {[str(p) for p in found]}")
    return found[0]


def missing_native_files(site_packages: pathlib.Path) -> list[tuple[pathlib.Path, pathlib.Path]]:
    """(source, destination) des fichiers natifs installés ici mais absents de l'application."""
    missing = []
    for r in runtime_requirements():
        for f in importlib.metadata.distribution(r.name).files or []:
            if (f.suffix in NATIVE or ".so." in f.name) and ".." not in f.parts:
                target = site_packages / f
                if not target.exists():
                    missing.append((pathlib.Path(f.locate()), target))
    return missing


def complete(bundle: pathlib.Path) -> None:
    site_packages = find_site_packages(bundle)
    for source, target in missing_native_files(site_packages):
        print(f"Ajouté : {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    # Les sources restent (voir pyproject.toml), mais Program Files est en lecture seule :
    # sans ces .pyc, Python recompilerait tout à chaque lancement.
    mode = py_compile.PycInvalidationMode.UNCHECKED_HASH
    compileall.compile_dir(site_packages, quiet=2, workers=0, invalidation_mode=mode)


def verify(bundle: pathlib.Path) -> None:
    site_packages, app = find_site_packages(bundle), find_app(bundle)
    problems = []

    # .keep : fichier vide ajouté par flet build sous macOS
    unexpected = {p.name for p in app.iterdir() if p.name != ".keep"} - {
        p.name
        for p in app.iterdir()
        if p.name in APP_ENTRIES or (p.suffix in (".py", ".pyc") and p.stem in APP_ENTRIES)
    }
    problems += [f"fichier de développement livré : {name}" for name in sorted(unexpected)]
    problems += [f"absent : {name}" for name in ("LICENSE", "THIRD_PARTY_NOTICES.md") if not (app / name).is_file()]

    if not list(site_packages.glob("librosa/core/notation.py")):
        problems.append("sources des bibliothèques absentes : Numba, donc l'analyse, ne fonctionnerait pas")

    if sys.platform != "darwin":
        suffix = ".exe" if sys.platform == "win32" else ""
        wanted = [f"bin/ffmpeg{suffix}", f"bin/ffprobe{suffix}", "LICENSE.txt"]
        problems += [f"absent : vendor/ffmpeg/{f}" for f in wanted if not (app / "vendor" / "ffmpeg" / f).is_file()]
        problems += [f"fichier natif absent : {target}" for _source, target in missing_native_files(site_packages)]

    shipped = {
        canonicalize_name(d.metadata["Name"]): d.version
        for d in importlib.metadata.distributions(path=[str(site_packages)])
    }
    expected = {canonicalize_name(r.name): str(r.specifier).removeprefix("==") for r in runtime_requirements()}
    for name in sorted(expected.keys() | shipped.keys()):
        if expected.get(name) != shipped.get(name):
            problems.append(f"{name} : version livrée {shipped.get(name)}, version testée {expected.get(name)}")

    size = sum(p.stat().st_size for p in bundle.rglob("*") if p.is_file() and not p.is_symlink())
    print(f"Taille de l'application : {size / 1e6:.0f} Mo")
    for problem in problems:
        print(f"::error::{problem}")
    if problems:
        raise SystemExit(1)
    print("Contenu de l'application vérifié")


def selftest(program: pathlib.Path, timeout: int = 180) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        report_path = pathlib.Path(tmp) / "rapport.json"
        env = {**os.environ, "AIC_SELF_TEST": str(report_path)}
        if sys.platform == "darwin":
            env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"  # comme une ouverture depuis le Finder
        process = subprocess.Popen([str(program.resolve())], env=env)
        try:
            process.wait(timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise SystemExit(f"::error::AIC n'a pas terminé son autotest en {timeout} s")
        if not report_path.exists():
            raise SystemExit(f"::error::AIC s'est arrêté sans rapport (code {process.returncode})")
        report = json.loads(report_path.read_text(encoding="utf-8"))
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if not report["ok"]:
        raise SystemExit("::error::L'autotest d'AIC a échoué")
    bundled = "vendor/ffmpeg/bin/" in str(report["ffmpeg"]).replace("\\", "/")
    if sys.platform != "darwin" and not bundled:
        raise SystemExit("::error::AIC n'utilise pas le FFmpeg livré")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, action in (("pin", pin), ("notices", notices)):
        commands.add_parser(name).set_defaults(action=lambda _args, action=action: action())
    for name, action in (("complete", complete), ("verify", verify), ("selftest", selftest)):
        command = commands.add_parser(name)
        command.add_argument("path", type=pathlib.Path)
        command.set_defaults(action=lambda args, action=action: action(args.path))
    args = parser.parse_args()
    args.action(args)


if __name__ == "__main__":
    main()
