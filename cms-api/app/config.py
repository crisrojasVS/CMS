import secrets
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    database_url: str = "sqlite:///./cms.db"
    jwt_secret: str = ""
    jwt_expire_minutes: int = 720
    cors_origins: str = "http://localhost:5173,http://localhost:4321"
    admin_email: str = ""
    admin_password: str = ""
    admin_name: str = "Admin"

    @model_validator(mode="after")
    def check_secret(self):
        if self.environment == "production" and len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET es obligatorio en producción (mínimo 32 caracteres)")
        if not self.jwt_secret:
            # Solo en desarrollo: las sesiones se cierran al reiniciar.
            self.jwt_secret = secrets.token_urlsafe(48)
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
