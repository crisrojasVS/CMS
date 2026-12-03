"""Datos iniciales: categorías del diseño y la cuenta del administrador."""

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import Settings
from .models import Category, Role, User
from .security import hash_password
from .services import slugify

log = logging.getLogger("uvicorn.error")

CATEGORIES = [
    "Permisos y accesos",
    "Errores de arranque",
    "Actualizaciones",
    "Rendimiento",
    "Dispositivos",
    "Aplicaciones",
    "Interfaz",
]


def seed(db: Session, settings: Settings) -> None:
    if db.scalar(select(func.count(Category.id))) == 0:
        db.add_all(Category(name=name, slug=slugify(name)) for name in CATEGORIES)

    email = settings.admin_email.strip().lower()
    if email and settings.admin_password:
        if db.scalar(select(User.id).where(User.email == email)) is None:
            if len(settings.admin_password) < 8 or len(settings.admin_password.encode()) > 72:
                raise ValueError("ADMIN_PASSWORD debe tener entre 8 y 72 caracteres")
            db.add(
                User(
                    name=settings.admin_name,
                    email=email,
                    password_hash=hash_password(settings.admin_password),
                    role=Role.ADMIN,
                )
            )
    elif db.scalar(select(User.id).where(User.role == Role.ADMIN)) is None:
        log.warning("No hay administrador: define ADMIN_EMAIL y ADMIN_PASSWORD en el .env")
    db.commit()
