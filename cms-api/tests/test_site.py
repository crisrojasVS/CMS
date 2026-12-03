"""Generar, vista previa y subir, con el Builder simulado."""

import json

import httpx
import pytest

from app import builder_client

BUILD_ID = "a" * 32


@pytest.fixture
def builder():
    seen = {"content": None, "deploys": 0}

    def handler(request: httpx.Request):
        assert request.headers["x-builder-key"] == "clave-de-prueba-del-builder-0123456789"
        path = request.url.path
        if path == "/status":
            return httpx.Response(200, json={"vercel_configured": True})
        if path == "/builds":
            seen["content"] = json.loads(request.content)
            return httpx.Response(201, json={"build_id": BUILD_ID, "pages": 3, "files": 8, "seconds": 2.5, "log": "ok"})
        if path.endswith("/deploy"):
            seen["deploys"] += 1
            return httpx.Response(200, json={"url": "https://blog.vercel.app", "deployment_id": "dpl", "state": "READY"})
        if path == f"/builds/{BUILD_ID}/files/":
            return httpx.Response(200, content=b"<h1>vista</h1>", headers={"content-type": "text/html; charset=utf-8"})
        return httpx.Response(404, json={"detail": "no"})

    builder_client.transport = httpx.MockTransport(handler)
    yield seen
    builder_client.transport = None


def test_only_admin(client, user, builder):
    for method, path in (("get", "/api/admin/site"), ("post", "/api/admin/build"), ("post", "/api/admin/deploy")):
        assert getattr(client, method)(path).status_code == 401
        assert getattr(client, method)(path, headers=user).status_code == 403


def test_build_preview_deploy(client, admin, user, builder):
    client.post("/api/admin/posts", json={"title": "Visible", "status": "published"}, headers=admin)
    client.post("/api/admin/posts", json={"title": "Borrador secreto"}, headers=admin)
    client.post("/api/me/posts", json={"title": "Pendiente"}, headers=user)

    state = client.get("/api/admin/site", headers=admin).json()
    assert state["builder_online"] and state["build"] is None and not state["outdated"]

    build = client.post("/api/admin/build", headers=admin)
    assert build.status_code == 201, build.text
    sent = builder["content"]
    assert [p["title"] for p in sent["posts"]] == ["Visible"]
    assert sent["api_url"] == "http://api.test"
    assert sent["app_url"] == "http://app.test" and "email" not in json.dumps(sent)

    page = client.get(f"/api/preview/{BUILD_ID}/")
    assert page.status_code == 200 and page.content == b"<h1>vista</h1>"
    assert page.headers["content-security-policy"].startswith("sandbox")
    assert "allow-same-origin" not in page.headers["content-security-policy"]
    assert client.get(f"/api/preview/{'b' * 32}/").status_code == 404
    assert client.get(f"/api/preview/{BUILD_ID}/no-existe").status_code == 404
    assert client.get(f"/api/preview/{BUILD_ID}/%2e%2e/%2e%2e/status").status_code == 404

    assert client.post("/api/admin/deploy", json={"build_id": "b" * 32}, headers=admin).status_code == 409
    assert builder["deploys"] == 0
    done = client.post("/api/admin/deploy", json={"build_id": BUILD_ID}, headers=admin)
    assert done.status_code == 200 and done.json()["deploy_url"] == "https://blog.vercel.app"

    state = client.get("/api/admin/site", headers=admin).json()
    assert state["last_deploy"]["deploy_state"] == "READY" and not state["outdated"]
    client.post("/api/admin/posts", json={"title": "Otra nueva", "status": "published"}, headers=admin)
    assert client.get("/api/admin/site", headers=admin).json()["outdated"]


def test_builder_down(client, admin):
    def refuse(request):
        raise httpx.ConnectError("sin conexión", request=request)

    builder_client.transport = httpx.MockTransport(refuse)
    try:
        assert client.get("/api/admin/site", headers=admin).json()["builder_online"] is False
        response = client.post("/api/admin/build", headers=admin)
        assert response.status_code == 503 and "Builder" in response.json()["detail"]
    finally:
        builder_client.transport = None
