"""Estas pruebas ejecutan Astro de verdad (necesitan 'npm install' en la carpeta sitio)."""

import hashlib
import json

import httpx
import pytest

from app import builder, vercel


def test_requires_key(client, content):
    assert client.post("/builds", json=content, headers={"X-Builder-Key": "otra"}).status_code == 401
    assert client.get("/status", headers={"X-Builder-Key": ""}).status_code == 401
    assert client.get("/health", headers={"X-Builder-Key": ""}).status_code == 200


def test_build_serve_and_sanitize(client, content):
    content["posts"][0]["content"] = (
        "## Hola\n<script>alert(1)</script>\n<img src=x onerror=alert(2)>\n[malo](javascript:alert(3))"
    )
    content["posts"][0]["title"] = "<b>Título</b>"
    result = client.post("/builds", json=content)
    assert result.status_code == 201, result.text
    build = result.json()
    assert build["pages"] == 4

    base = f"/builds/{build['build_id']}/files"
    home = client.get(f"{base}/")
    assert home.status_code == 200 and "SolusBlog" in home.text
    page = client.get(f"{base}/guia/error-0x800f0922/").text
    assert "<h2>Hola</h2>" in page
    for dangerous in ("<script>alert", "onerror", 'href="javascript', "<b>Título"):
        assert dangerous not in page
    assert client.get(f"{base}/styles.css").headers["content-type"].startswith("text/css")
    assert client.get(f"{base}/no-existe").status_code == 404


def test_cannot_leave_build_folder(client, content, settings):
    build_id = client.post("/builds", json=content).json()["build_id"]
    site = builder.site_path(settings, build_id)
    for path in ("../content.json", "..\\content.json", "/etc/passwd", "C:/Windows/win.ini", "\0"):
        assert builder.resolve_file(site, path) is None
    assert client.get(f"/builds/{build_id}/files/%2e%2e/content.json").status_code == 404
    assert client.get("/builds/..%2f..%2f/files/x").status_code == 404


def test_old_builds_are_removed(client, content, settings):
    ids = [client.post("/builds", json=content).json()["build_id"] for _ in range(3)]
    assert builder.site_path(settings, ids[0]) is None
    assert builder.site_path(settings, ids[2]) is not None


def test_build_error_is_reported(client, content, settings):
    del content["landing"]["hero"]
    response = client.post("/builds", json=content)
    assert response.status_code == 422 and response.json()["detail"]
    assert not any(settings.builds_dir.iterdir())


def test_deploy_without_token(client, content):
    build_id = client.post("/builds", json=content).json()["build_id"]
    response = client.post(f"/builds/{build_id}/deploy")
    assert response.status_code == 422 and "VERCEL_TOKEN" in response.json()["detail"]


def test_deploy_uploads_files_and_creates_deployment(settings, tmp_path):
    """Vercel simulado: comprueba lo que se envía sin usar un token real."""
    settings.vercel_token = "token-falso"
    site = tmp_path / "site"
    (site / "guia").mkdir(parents=True)
    (site / "index.html").write_text("<h1>hola</h1>", encoding="utf-8")
    (site / "guia" / "index.html").write_text("guia", encoding="utf-8")
    uploaded, created = {}, {}

    def handler(request: httpx.Request):
        assert request.headers["authorization"] == "Bearer token-falso"
        if request.url.path == "/v2/files":
            assert request.headers["x-vercel-digest"] == hashlib.sha1(request.content).hexdigest()
            uploaded[request.headers["x-vercel-digest"]] = request.content
            return httpx.Response(200, json={})
        if request.method == "POST":
            created.update(json.loads(request.content))
            return httpx.Response(200, json={"id": "dpl_1", "readyState": "QUEUED"})
        return httpx.Response(
            200,
            json={"id": "dpl_1", "readyState": "READY", "url": "solusblog-abc123.vercel.app", "alias": ["solusblog.vercel.app"]},
        )

    result = vercel.deploy(settings, site, transport=httpx.MockTransport(handler))
    assert result == {"url": "https://solusblog.vercel.app", "deployment_id": "dpl_1", "state": "READY"}
    assert [f["file"] for f in created["files"]] == ["guia/index.html", "index.html"]
    assert all(f["sha"] in uploaded for f in created["files"])
    assert created["target"] == "production"


def test_deploy_error_message(settings, tmp_path):
    (tmp_path / "index.html").write_text("x", encoding="utf-8")
    transport = httpx.MockTransport(lambda _: httpx.Response(403, json={"error": {"message": "token inválido"}}))
    with pytest.raises(vercel.DeployFailed, match="token inválido"):
        vercel.deploy(settings, tmp_path, transport=transport)


def test_site_reports_views_only_when_there_is_an_api(client, content):
    content["api_url"] = "https://api.example.com/"
    build_id = client.post("/builds", json=content).json()["build_id"]
    base = f"/builds/{build_id}/files"
    page = client.get(f"{base}/guia/error-0x800f0922/").text
    assert 'src="../../metricas.js"' in page and 'data-api="https://api.example.com"' in page
    assert 'data-post="error-0x800f0922"' in page and "data-post" not in client.get(f"{base}/").text
    assert client.get(f"{base}/metricas.js").status_code == 200

    content["api_url"] = ""
    build_id = client.post("/builds", json=content).json()["build_id"]
    assert "metricas.js" not in client.get(f"/builds/{build_id}/files/").text
