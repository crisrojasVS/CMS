import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import Settings, get_settings  # noqa: E402
from app.main import app  # noqa: E402

KEY = "clave-de-prueba-del-builder-0123456789"


@pytest.fixture
def settings(tmp_path):
    return Settings(_env_file=None, builder_key=KEY, builds_dir=tmp_path / "builds", keep_builds=2, vercel_token="")


@pytest.fixture
def client(settings):
    app.dependency_overrides[get_settings] = lambda: settings
    yield TestClient(app, headers={"X-Builder-Key": KEY})
    app.dependency_overrides.clear()


@pytest.fixture
def content():
    return json.loads((ROOT.parent / "sitio" / "content.example.json").read_text(encoding="utf-8"))
