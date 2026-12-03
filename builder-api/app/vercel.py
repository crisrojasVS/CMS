"""Sube un sitio ya generado a Vercel con su API REST."""

import hashlib
import time
from pathlib import Path

import httpx

from .config import Settings

API = "https://api.vercel.com"
FINAL_STATES = {"READY", "ERROR", "CANCELED", "BLOCKED"}


class DeployFailed(Exception):
    pass


def _check(response: httpx.Response) -> dict:
    try:
        data = response.json()
    except ValueError:
        data = {}
    if response.is_error:
        message = (data.get("error") or {}).get("message") if isinstance(data, dict) else None
        raise DeployFailed(f"Vercel respondió {response.status_code}: {message or 'error desconocido'}")
    return data


def deploy(settings: Settings, site: Path, transport: httpx.BaseTransport | None = None) -> dict:
    params = {"teamId": settings.vercel_team_id} if settings.vercel_team_id else {}
    headers = {"Authorization": f"Bearer {settings.vercel_token}"}
    try:
        with httpx.Client(base_url=API, headers=headers, timeout=60, transport=transport) as client:
            files = []
            for path in sorted(p for p in site.rglob("*") if p.is_file()):
                data = path.read_bytes()
                sha = hashlib.sha1(data).hexdigest()
                _check(
                    client.post(
                        "/v2/files",
                        params=params,
                        content=data,
                        headers={"Content-Type": "application/octet-stream", "x-vercel-digest": sha},
                    )
                )
                files.append({"file": path.relative_to(site).as_posix(), "sha": sha, "size": len(data)})

            deployment = _check(
                client.post(
                    "/v13/deployments",
                    params={**params, "skipAutoDetectionConfirmation": "1"},
                    json={
                        "name": settings.vercel_project,
                        "target": "production",
                        "files": files,
                        # Son archivos ya generados: Vercel no tiene que compilar nada.
                        "projectSettings": {"framework": None},
                    },
                )
            )
            deadline = time.monotonic() + settings.deploy_timeout
            while deployment.get("readyState") not in FINAL_STATES and time.monotonic() < deadline:
                time.sleep(2)
                deployment = _check(client.get(f"/v13/deployments/{deployment['id']}", params=params))
    except httpx.HTTPError:
        raise DeployFailed("No se pudo conectar con Vercel") from None

    state = deployment.get("readyState", "UNKNOWN")
    if state in ("ERROR", "CANCELED", "BLOCKED"):
        raise DeployFailed(deployment.get("errorMessage") or f"El despliegue terminó en estado {state}")
    # La dirección de producción es el alias más corto; "url" es la de este despliegue.
    host = min(deployment.get("alias") or [deployment.get("url", "")], key=len)
    return {"url": f"https://{host}" if host else "", "deployment_id": deployment.get("id", ""), "state": state}
