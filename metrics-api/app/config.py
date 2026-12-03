from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    mongo_url: str = "mongodb://localhost:27017"
    mongo_db: str = "metricas"
    metrics_key: str = ""

    @model_validator(mode="after")
    def check(self):
        if self.environment == "production":
            if len(self.metrics_key) < 24:
                raise ValueError("METRICS_KEY es obligatoria en producción (mínimo 24 caracteres)")
            if self.mongo_url.startswith("mongomock"):
                raise ValueError("mongomock es solo para pruebas")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
