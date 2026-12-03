"""Ejecuta Astro con el contenido que envía el CMS."""

import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from pathlib import Path

from .config import Settings

BUILD_ID = re.compile(r"[0-9a-f]{32}")
ANSI = re.compile(r"\x1b\[[0-9;]*m")
# Astro usa carpetas temporales compartidas, así que se genera un sitio a la vez.
_lock = threading.Lock()


class Busy(Exception):
    pass


class BuildFailed(Exception):
    pass


def site_path(settings: Settings, build_id: str) -> Path | None:
    if not BUILD_ID.fullmatch(build_id):
        return None
    path = settings.builds_dir / build_id / "site"
    return path if path.is_dir() else None


def resolve_file(site: Path, path: str) -> Path | None:
    """Archivo pedido dentro del sitio generado; nunca permite salir de la carpeta."""
    root = site.resolve()
    try:
        target = (root / path).resolve()
        if not target.is_relative_to(root):
            return None
        if target.is_dir():
            target = target / "index.html"
        return target if target.is_file() else None
    except (OSError, ValueError):
        return None


def run_build(settings: Settings, content: dict) -> dict:
    if not _lock.acquire(blocking=False):
        raise Busy
    try:
        return _build(settings, content)
    finally:
        _lock.release()


def _build(settings: Settings, content: dict) -> dict:
    astro = settings.site_dir / "node_modules" / "astro" / "bin" / "astro.mjs"
    if not astro.is_file():
        raise BuildFailed(f"Falta instalar el sitio: ejecuta 'npm install' en {settings.site_dir.name}")

    build_id = secrets.token_hex(16)
    folder = settings.builds_dir / build_id
    folder.mkdir(parents=True)
    content_file = folder / "content.json"
    content_file.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")

    # El proceso de Astro no necesita conocer las claves.
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("VERCEL_TOKEN", "BUILDER_KEY")}
    env.update(CONTENT_FILE=str(content_file), ASTRO_TELEMETRY_DISABLED="1", NO_COLOR="1")
    started = time.monotonic()
    try:
        result = subprocess.run(
            [settings.node_binary, str(astro), "build", "--outDir", str(folder / "site")],
            cwd=settings.site_dir,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=settings.build_timeout,
        )
    except subprocess.TimeoutExpired:
        shutil.rmtree(folder, ignore_errors=True)
        raise BuildFailed(f"Astro tardó más de {settings.build_timeout} segundos") from None
    except FileNotFoundError:
        shutil.rmtree(folder, ignore_errors=True)
        raise BuildFailed("No se encontró Node.js") from None

    log = ANSI.sub("", result.stdout + result.stderr).strip()[-8000:]
    site = folder / "site"
    if result.returncode != 0 or not (site / "index.html").is_file():
        shutil.rmtree(folder, ignore_errors=True)
        raise BuildFailed(log or "Astro no generó el sitio")

    files = [p for p in site.rglob("*") if p.is_file()]
    _remove_old(settings, keep=build_id)
    return {
        "build_id": build_id,
        "pages": sum(p.suffix == ".html" for p in files),
        "files": len(files),
        "seconds": round(time.monotonic() - started, 1),
        "log": log,
    }


def _remove_old(settings: Settings, keep: str) -> None:
    builds = sorted(
        (p for p in settings.builds_dir.iterdir() if p.is_dir() and BUILD_ID.fullmatch(p.name) and p.name != keep),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for old in builds[max(settings.keep_builds - 1, 0):]:
        shutil.rmtree(old, ignore_errors=True)
