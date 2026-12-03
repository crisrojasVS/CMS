from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    builder_key: str = ""
    site_dir: Path = ROOT.parent / "sitio"
    builds_dir: Path = ROOT / "builds"
    build_timeout: int = 180
    keep_builds: int = 3
    node_binary: str = "node"
    vercel_token: str = ""
    vercel_project: str = "solusblog"
    vercel_team_id: str = ""
    deploy_timeout: int = 90

    @model_validator(mode="after")
    def check(self):
        if self.environment == "production" and len(self.builder_key) < 24:
            raise ValueError("BUILDER_KEY es obligatoria en producción (mínimo 24 caracteres)")
        # Las rutas relativas del .env parten de la carpeta builder-api.
        self.site_dir = (ROOT / self.site_dir).resolve()
        self.builds_dir = (ROOT / self.builds_dir).resolve()
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
