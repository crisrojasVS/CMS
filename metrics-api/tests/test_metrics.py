from datetime import datetime, timedelta, timezone

from app import store

QUERY = """{ metricas(blogId: 1, dias: 7) {
  visitas visitantesUnicos tiempoPromedio tiempoTotal totalVisitas totalVisitantes
  variacionVisitas variacionVisitantes
  porDia { fecha visitas visitantes }
  masVistas { slug visitas visitantes tiempoPromedio }
} }"""


def event(view, visitor, slug=None, seconds=0):
    return {"view_id": f"vista-{view:04}", "visitor_id": f"visitante-{visitor}", "path": "/", "post_slug": slug, "seconds": seconds}


def metrics(client):
    response = client.post("/graphql", json={"query": QUERY})
    assert response.status_code == 200, response.text
    assert "errors" not in response.json(), response.text
    return response.json()["data"]["metricas"]


def test_requires_key(client):
    assert client.post("/events", json=event(1, 1), headers={"X-Metrics-Key": "otra"}).status_code == 401
    assert client.post("/graphql", json={"query": QUERY}, headers={"X-Metrics-Key": ""}).status_code == 401
    assert client.get("/health", headers={"X-Metrics-Key": ""}).status_code == 200


def test_empty(client):
    data = metrics(client)
    assert data["visitas"] == 0 and data["variacionVisitas"] is None
    assert len(data["porDia"]) == 7 and data["masVistas"] == []


def test_views_time_and_most_viewed(client):
    for body in (
        event(1, "a", "error-1"),
        event(1, "a", "error-1", 30),  # la misma vista, con el tiempo al salir
        event(1, "a", "error-1", 10),  # un aviso atrasado no reduce el tiempo
        event(2, "b", "error-1", 50),
        event(3, "a", "error-2", 20),
        event(4, "a"),  # portada
    ):
        assert client.post("/events", json=body).status_code == 204

    data = metrics(client)
    assert data["visitas"] == 4 and data["visitantesUnicos"] == 2
    assert data["tiempoTotal"] == 100 and data["tiempoPromedio"] == 25
    assert data["porDia"][-1] == {"fecha": datetime.now(timezone.utc).date().isoformat(), "visitas": 4, "visitantes": 2}
    assert data["masVistas"][0] == {"slug": "error-1", "visitas": 2, "visitantes": 2, "tiempoPromedio": 40}
    assert data["masVistas"][1]["slug"] == "error-2"


def test_compares_with_previous_week(client):
    old = (datetime.now(timezone.utc).date() - timedelta(days=8)).isoformat()
    store.views().insert_one({"view_id": "antigua-0001", "visitor_id": "visitante-z", "blog_id": 1, "day": old, "seconds": 0, "post_slug": None})
    for n in range(3):
        client.post("/events", json=event(n, n))
    data = metrics(client)
    assert data["variacionVisitas"] == 200.0 and data["totalVisitas"] == 4


def test_rejects_bad_events(client):
    for change in ({"seconds": -1}, {"seconds": 999999}, {"view_id": "x"}, {"visitor_id": {"$ne": None}}, {"path": "a" * 400}):
        assert client.post("/events", json={**event(1, 1), **change}).status_code == 422
