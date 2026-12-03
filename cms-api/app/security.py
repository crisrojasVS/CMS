import time
from datetime import timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db, utcnow
from .models import Role, User

ALGORITHM = "HS256"
bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    encoded = password.encode()
    if len(encoded) > 72:
        return False
    return bcrypt.checkpw(encoded, password_hash.encode())


# Se compara contra este hash cuando el correo no existe, para tardar lo mismo.
DUMMY_HASH = hash_password("contraseña-que-nadie-usa")


def create_token(user: User) -> str:
    settings = get_settings()
    now = utcnow()
    payload = {"sub": str(user.id), "iat": now, "exp": now + timedelta(minutes=settings.jwt_expire_minutes)}
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


class LoginLimiter:
    """Frena intentos de adivinar contraseñas (en memoria)."""

    def __init__(self, max_failures: int = 8, window_seconds: int = 300):
        self.max_failures = max_failures
        self.window = window_seconds
        self.failures: dict[str, list[float]] = {}

    def _recent(self, key: str) -> list[float]:
        limit = time.monotonic() - self.window
        recent = [t for t in self.failures.get(key, []) if t > limit]
        if recent:
            self.failures[key] = recent
        else:
            self.failures.pop(key, None)
        return recent

    def check(self, key: str) -> None:
        if len(self._recent(key)) >= self.max_failures:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Demasiados intentos. Espera unos minutos.")

    def fail(self, key: str) -> None:
        self.failures[key] = [*self._recent(key), time.monotonic()]

    def reset(self, key: str) -> None:
        self.failures.pop(key, None)


login_limiter = LoginLimiter()


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"})


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise _unauthorized("Inicia sesión para continuar")
    try:
        payload = jwt.decode(
            credentials.credentials,
            get_settings().jwt_secret,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, ValueError):
        raise _unauthorized("Sesión inválida o vencida") from None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _unauthorized("Sesión inválida o vencida")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != Role.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el administrador puede hacer esto")
    return user
