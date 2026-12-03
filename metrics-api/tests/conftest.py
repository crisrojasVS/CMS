import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
KEY = "clave-de-prueba-de-metricas-0123456789"
os.environ.update(ENVIRONMENT="development", MONGO_URL="mongomock://", METRICS_KEY=KEY)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import store  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture
def client():
    store.views.cache_clear()
    with TestClient(app, headers={"X-Metrics-Key": KEY}) as test_client:
        yield test_client
