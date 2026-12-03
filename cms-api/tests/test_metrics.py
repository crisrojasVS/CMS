"""Vistas del sitio y analíticas, con la API de Métricas simulada."""

import json

import httpx
import pytest

from app import metrics_client
from app.routers import metrics as router


@pytest.fixture
def metrics():
    seen = {"events": [], "online": True}

    def handler(request: httpx.Request):
        assert request.headers["x-metrics-key"] == "clave-de-prueba-de-metricas-0123456789"
        if not seen["online"]:
            raise httpx.ConnectError("apagada")
        if request.url.path == "/events":
            seen["events"].append(json.loads(request.content))
            return httpx.Response(204)
        page = {"slug": "pantalla-azul", "visitas": 3, "visitantes": 2, "tiempo_promedio": 40}
        data = {
            "visitas": 3, "visitantes_unicos": 2, "tiempo_promedio": 40, "tiempo_total": 120,
            "total_visitas": 3, "total_visitantes": 2, "variacion_visitas": None, "variacion_visitantes": None,
            "por_dia": [{"fecha": "2026-01-01", "visitas": 3, "visitantes": 2}], "mas_vistas": [page],
        }
        return httpx.Response(200, json={"data": {"metricas": data}})

    router.limiter.counts = {}
    metrics_client.transport = httpx.MockTransport(handler)
    yield seen
    metrics_client.transport = None


def view(**changes):
    return {"view_id": "vista-0001", "visitor_id": "visitante-1", "path": "/guia/x/", "seconds": 5, **changes}


def send(client, body):
    # Igual que navigator.sendBeacon: texto plano y sin sesión.
    return client.post("/api/metrics/events", content=json.dumps(body), headers={"Content-Type": "text/plain"})


def test_forwards_views(client, admin, metrics):
    client.post("/api/admin/posts", json={"title": "Pantalla azul", "status": "published"}, headers=admin)
    assert send(client, view(post_slug="pantalla-azul", blog_id=99)).status_code == 204
    assert send(client, view(post_slug="inventada")).status_code == 204
    first, second = metrics["events"]
    assert first["post_slug"] == "pantalla-azul" and first["blog_id"] == 1
    assert second["post_slug"] is None


def test_rejects_bad_views(client, metrics):
    assert send(client, view(seconds=-1)).status_code == 422
    assert send(client, view(path="javascript:1")).status_code == 422
    assert client.post("/api/metrics/events", content=b"no es json").status_code == 422
    assert send(client, view(path="/" + "a" * 2000)).status_code == 413
    assert metrics["events"] == []


def test_limits_floods(client, metrics, monkeypatch):
    monkeypatch.setattr(router.limiter, "limit", 3)
    codes = [send(client, view()).status_code for _ in range(5)]
    assert codes == [204, 204, 204, 429, 429]


def test_admin_metrics(client, admin, user, metrics):
    client.post("/api/admin/posts", json={"title": "Pantalla azul", "status": "published"}, headers=admin)
    assert client.get("/api/admin/metrics").status_code == 401
    assert client.get("/api/admin/metrics", headers=user).status_code == 403
    data = client.get("/api/admin/metrics?days=7", headers=admin).json()
    assert data["online"] and data["visitas"] == 3
    assert data["mas_vistas"][0]["titulo"] == "Pantalla azul"


def test_metrics_down_does_not_break_anything(client, admin, metrics):
    metrics["online"] = False
    assert send(client, view()).status_code == 204
    response = client.get("/api/admin/metrics", headers=admin)
    assert response.status_code == 200 and response.json()["online"] is False
