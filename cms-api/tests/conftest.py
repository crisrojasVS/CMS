import os
import tempfile

# Se configura antes de importar la aplicación. Las pruebas usan SQLite temporal.
_dir = tempfile.mkdtemp()
os.environ.update(
    ENVIRONMENT="development",
    DATABASE_URL=f"sqlite:///{_dir}/test.db".replace("\\", "/"),
    JWT_SECRET="secreto-solo-para-pruebas-0123456789abcdef",
    ADMIN_EMAIL="admin@example.com",
    ADMIN_PASSWORD="clave-de-prueba",
    ADMIN_NAME="Admin",
    BUILDER_KEY="clave-de-prueba-del-builder-0123456789",
    BUILDER_URL="http://builder.test",
    APP_URL="http://app.test",
    METRICS_KEY="clave-de-prueba-de-metricas-0123456789",
    METRICS_URL="http://metrics.test",
    PUBLIC_API_URL="http://api.test",
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.security import login_limiter  # noqa: E402


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    login_limiter.failures.clear()
    with TestClient(app) as test_client:
        yield test_client


def _headers(response):
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def admin(client):
    return _headers(client.post("/api/auth/login", json={"email": "admin@example.com", "password": "clave-de-prueba"}))


@pytest.fixture
def register(client):
    def create(email="ana@example.com", name="Ana"):
        return _headers(
            client.post("/api/auth/register", json={"name": name, "email": email, "password": "clave-de-prueba"})
        )

    return create


@pytest.fixture
def user(register):
    return register()
