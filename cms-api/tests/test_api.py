POST = {
    "title": "Cómo solucionar el error 0x80070005 en Windows 11",
    "summary": "Acceso denegado al actualizar",
    "content": "## Síntomas\nEjecuta `sfc /scannow`.",
    "tags": ["#Permisos", "error", "error"],
}


def test_health_and_seed(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert len(client.get("/api/categories").json()) == 7


def test_register_cannot_choose_role(client):
    body = {"name": "Eva", "email": "eva@example.com", "password": "clave-de-prueba", "role": "admin"}
    created = client.post("/api/auth/register", json=body)
    assert created.status_code == 201
    assert created.json()["user"]["role"] == "user"
    assert "password" not in str(created.json()["user"])
    assert client.post("/api/auth/register", json=body).status_code == 409


def test_login_errors_and_limit(client):
    bad = {"email": "admin@example.com", "password": "incorrecta"}
    codes = [client.post("/api/auth/login", json=bad).status_code for _ in range(9)]
    assert codes == [401] * 8 + [429]


def test_admin_routes_are_protected(client, user):
    assert client.get("/api/admin/posts").status_code == 401
    assert client.get("/api/admin/posts", headers=user).status_code == 403
    assert client.put("/api/admin/landing", json={}, headers=user).status_code == 403
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer falso"}).status_code == 401


def test_admin_post_lifecycle(client, admin):
    created = client.post("/api/admin/posts", json=POST, headers=admin).json()
    assert created["slug"] == "como-solucionar-el-error-0x80070005-en-windows-11"
    assert created["status"] == "draft"
    assert created["tags"] == ["error", "permisos"]
    assert client.get(f"/api/posts/{created['slug']}").status_code == 404  # borrador privado

    second = client.post("/api/admin/posts", json=POST, headers=admin).json()
    assert second["slug"].endswith("-2")

    published = client.put(
        f"/api/admin/posts/{created['id']}", json={**POST, "status": "published"}, headers=admin
    ).json()
    assert published["published_at"] and published["slug"] == created["slug"]
    assert client.get("/api/posts", params={"q": "sfc", "tag": "permisos"}).json()["total"] == 1

    stats = client.get("/api/admin/stats", headers=admin).json()
    assert (stats["total"], stats["published"], stats["drafts"]) == (2, 1, 1)
    assert stats["last_published_at"]

    assert client.delete(f"/api/admin/posts/{created['id']}", headers=admin).status_code == 204
    assert client.get(f"/api/posts/{created['slug']}").status_code == 404


def test_user_post_needs_approval(client, admin, user, register):
    created = client.post("/api/me/posts", json={**POST, "status": "published"}, headers=user).json()
    assert created["status"] == "pending"
    assert client.get("/api/posts").json()["total"] == 0

    client.post(f"/api/admin/posts/{created['id']}/approve", headers=admin)
    assert client.get("/api/posts").json()["total"] == 1

    edited = client.put(f"/api/me/posts/{created['id']}", json=POST, headers=user).json()
    assert edited["status"] == "pending"

    other = register("luis@example.com", "Luis")
    assert client.put(f"/api/me/posts/{created['id']}", json=POST, headers=other).status_code == 404
    assert client.delete(f"/api/me/posts/{created['id']}", headers=other).status_code == 404
    assert client.delete(f"/api/me/posts/{created['id']}", headers=user).status_code == 204


def test_comments(client, admin, user, register):
    post = client.post("/api/admin/posts", json={**POST, "status": "published"}, headers=admin).json()
    url = f"/api/posts/{post['slug']}/comments"
    assert client.post(url, json={"body": "hola"}).status_code == 401
    assert client.post(url, json={"body": "   "}, headers=user).status_code == 422

    comment = client.post(url, json={"body": "Me funcionó"}, headers=user).json()
    other = register("luis@example.com", "Luis")
    path = f"/api/comments/{comment['id']}"
    assert client.put(path, json={"body": "x"}, headers=other).status_code == 403
    assert client.delete(path, headers=other).status_code == 403
    assert client.put(path, json={"body": "x"}, headers=admin).status_code == 403
    assert client.put(path, json={"body": "Editado"}, headers=user).json()["updated_at"]

    listed = client.get("/api/admin/comments", headers=admin).json()
    assert listed["items"][0]["post_slug"] == post["slug"]
    assert client.delete(path, headers=admin).status_code == 204  # moderación
    assert client.get(url).json() == []


def test_blocked_user_loses_access(client, admin, user):
    me = client.get("/api/auth/me", headers=user).json()
    client.patch(f"/api/admin/users/{me['id']}", json={"is_active": False}, headers=admin)
    assert client.get("/api/auth/me", headers=user).status_code == 401


def test_landing(client, admin):
    landing = client.get("/api/landing").json()
    assert landing["latest"]["title"] == "Últimas guías"
    landing["hero"]["title"] = "Nuevo título"
    landing["about"]["visible"] = False
    assert client.put("/api/admin/landing", json=landing, headers=admin).status_code == 200
    saved = client.get("/api/landing").json()
    assert saved["hero"]["title"] == "Nuevo título" and saved["about"]["visible"] is False

    landing["nav"] = [{"label": "Mal", "url": "javascript:alert(1)"}]
    assert client.put("/api/admin/landing", json=landing, headers=admin).status_code == 422


def test_validation(client, admin):
    for change in (
        {"title": "a"},
        {"cover_image_url": "javascript:alert(1)"},
        {"tags": [str(n) for n in range(11)]},
        {"category_id": 999},
    ):
        assert client.post("/api/admin/posts", json={**POST, **change}, headers=admin).status_code == 422


def test_categories(client, admin):
    created = client.post("/api/admin/categories", json={"name": "Redes"}, headers=admin)
    assert created.json()["slug"] == "redes"
    assert client.post("/api/admin/categories", json={"name": "Redes"}, headers=admin).status_code == 409
    post = client.post("/api/admin/posts", json={**POST, "category_id": created.json()["id"]}, headers=admin).json()
    client.delete(f"/api/admin/categories/{created.json()['id']}", headers=admin)
    assert client.get(f"/api/admin/posts/{post['id']}", headers=admin).json()["category"] is None
