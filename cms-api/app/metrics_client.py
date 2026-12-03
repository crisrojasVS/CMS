"""Comunicación con la API de Métricas."""

import logging

import httpx

from .config import get_settings

log = logging.getLogger("uvicorn.error")

# Las pruebas lo reemplazan para simular Métricas.
transport: httpx.BaseTransport | None = None


def _post(path: str, body: dict, timeout: float) -> httpx.Response:
    settings = get_settings()
    with httpx.Client(
        base_url=settings.metrics_url,
        headers={"X-Metrics-Key": settings.metrics_key},
        timeout=timeout,
        transport=transport,
    ) as client:
        response = client.post(path, json=body)
        response.raise_for_status()
        return response


def send_event(event: dict) -> None:
    """Si Métricas está caída la vista se pierde; el sitio nunca debe fallar por esto."""
    try:
        _post("/events", event, timeout=3)
    except httpx.HTTPError as error:
        log.warning("No se pudo guardar una vista: %s", type(error).__name__)


def query(graphql: str, variables: dict) -> dict | None:
    """Devuelve los datos, o None si Métricas no responde bien."""
    try:
        payload = _post("/graphql", {"query": graphql, "variables": variables}, timeout=8).json()
    except (httpx.HTTPError, ValueError) as error:
        log.warning("No se pudieron leer las métricas: %s", type(error).__name__)
        return None
    if payload.get("errors"):
        log.warning("La API de Métricas rechazó la consulta")
        return None
    return payload.get("data")
