"""Generar el sitio, verlo en la vista previa y subirlo a Vercel."""

import hashlib
import json
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import builder_client
from ..config import get_settings
from ..database import get_db, utcnow
from ..models import Category, Post, PostStatus, SiteBuild
from ..schemas import BuildOut, DeployIn, PostOut, SiteStateOut
from ..security import require_admin
from .landing import read_landing

router = APIRouter(prefix="/api/admin", tags=["Admin · Sitio"], dependencies=[Depends(require_admin)])
preview = APIRouter(prefix="/api/preview", tags=["Vista previa"])

# La vista previa contiene texto de usuarios: se aísla para que no pueda tocar la sesión.
PREVIEW_HEADERS = {
    "Content-Security-Policy": "sandbox allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox",
    # Al estar aislada, el navegador pide las tipografías como si fueran de otro origen.
    "Access-Control-Allow-Origin": "*",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


def site_content(db: Session) -> dict:
    """Todo lo que Astro necesita. Solo incluye publicaciones publicadas."""
    posts = db.scalars(
        select(Post).where(Post.status == PostStatus.PUBLISHED).order_by(Post.published_at.desc(), Post.id.desc())
    ).all()
    categories = db.scalars(select(Category).order_by(Category.name)).all()
    return {
        "app_url": get_settings().app_url,
        "api_url": get_settings().public_api_url.rstrip("/"),
        "landing": read_landing(db).model_dump(mode="json", exclude={"updated_at"}),
        "categories": [{"id": c.id, "name": c.name, "slug": c.slug} for c in categories],
        "posts": [PostOut.model_validate(p).model_dump(mode="json") for p in posts],
    }


def content_hash(content: dict) -> str:
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def latest_build(db: Session) -> SiteBuild | None:
    return db.scalar(select(SiteBuild).order_by(SiteBuild.id.desc()).limit(1))


def latest_deploy(db: Session) -> SiteBuild | None:
    return db.scalar(select(SiteBuild).where(SiteBuild.deployed_at.is_not(None)).order_by(SiteBuild.deployed_at.desc()).limit(1))


@router.get("/site", response_model=SiteStateOut)
def site_state(db: Session = Depends(get_db)):
    online, vercel = False, False
    try:
        vercel = bool(builder_client.call("GET", "/status", timeout=4).get("vercel_configured"))
        online = True
    except HTTPException:
        pass
    build, deployed = latest_build(db), latest_deploy(db)
    return SiteStateOut(
        builder_online=online,
        vercel_configured=vercel,
        outdated=build is not None and build.content_hash != content_hash(site_content(db)),
        build=build,
        last_deploy=deployed,
    )


@router.post("/build", response_model=BuildOut, status_code=status.HTTP_201_CREATED)
def build_site(db: Session = Depends(get_db)):
    content = site_content(db)
    # Astro puede tardar; no se mantiene abierta la transacción de lectura mientras tanto.
    db.rollback()
    result = builder_client.call("POST", "/builds", timeout=200, json=content)
    build = SiteBuild(
        build_id=result["build_id"],
        posts_count=len(content["posts"]),
        pages=result["pages"],
        seconds=result["seconds"],
        log=result["log"],
        content_hash=content_hash(content),
    )
    db.add(build)
    db.commit()
    return build


@router.post("/deploy", response_model=BuildOut)
def deploy_site(data: DeployIn, db: Session = Depends(get_db)):
    build = latest_build(db)
    # Solo se sube exactamente lo que se acaba de ver en la vista previa.
    if build is None or build.build_id != data.build_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "Hay un sitio más nuevo, revisa la vista previa antes de subir")
    result = builder_client.call("POST", f"/builds/{build.build_id}/deploy", timeout=300)
    build.deployed_at = utcnow()
    build.deploy_url = result["url"]
    build.deploy_state = result["state"]
    db.commit()
    return build


@preview.get("/{build_id}/{path:path}")
def preview_file(build_id: str, path: str, db: Session = Depends(get_db)):
    # El identificador es aleatorio y solo lo conoce el admin (un iframe no puede enviar la sesión).
    if db.scalar(select(SiteBuild.id).where(SiteBuild.build_id == build_id)) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vista previa no encontrada")
    if any(part in (".", "..") for part in path.replace("\\", "/").split("/")):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Archivo no encontrado")
    response = builder_client.request("GET", f"/builds/{build_id}/files/{quote(path)}")
    if not response.is_success:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Archivo no encontrado; genera el sitio de nuevo")
    return Response(response.content, media_type=response.headers.get("content-type"), headers=PREVIEW_HEADERS)
