"""API Builder: genera el sitio con Astro y lo sube a Vercel. Solo la usa la API del CMS."""

import mimetypes
import secrets

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import builder, vercel
from .config import Settings, get_settings

mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("text/javascript", ".js")


def require_key(x_builder_key: str = Header(""), settings: Settings = Depends(get_settings)):
    # Sin clave configurada (solo posible en desarrollo) no se pide.
    if settings.builder_key and not secrets.compare_digest(x_builder_key.encode(), settings.builder_key.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Clave del Builder incorrecta")


class Content(BaseModel):
    app_url: str
    api_url: str = ""
    landing: dict
    categories: list[dict]
    posts: list[dict]


show_docs = get_settings().environment != "production"
app = FastAPI(
    title="SolusBlog · API Builder",
    version="0.1.0",
    docs_url="/docs" if show_docs else None,
    redoc_url=None,
    openapi_url="/openapi.json" if show_docs else None,
)
private = APIRouter(dependencies=[Depends(require_key)])


@app.get("/health")
def health():
    return {"status": "ok"}


@private.get("/status")
def builder_status(settings: Settings = Depends(get_settings)):
    return {"vercel_configured": bool(settings.vercel_token), "vercel_project": settings.vercel_project}


@private.post("/builds", status_code=status.HTTP_201_CREATED)
def create_build(content: Content, settings: Settings = Depends(get_settings)):
    try:
        return builder.run_build(settings, content.model_dump())
    except builder.Busy:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya se está generando un sitio, espera un momento") from None
    except builder.BuildFailed as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None


def _site(settings: Settings, build_id: str):
    site = builder.site_path(settings, build_id)
    if site is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ese sitio generado ya no existe, genera uno nuevo")
    return site


@private.get("/builds/{build_id}/files/{path:path}")
def build_file(build_id: str, path: str, settings: Settings = Depends(get_settings)):
    target = builder.resolve_file(_site(settings, build_id), path)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Archivo no encontrado")
    return FileResponse(target)


@private.post("/builds/{build_id}/deploy")
def deploy_build(build_id: str, settings: Settings = Depends(get_settings)):
    site = _site(settings, build_id)
    if not settings.vercel_token:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Falta VERCEL_TOKEN en el .env del Builder")
    try:
        return vercel.deploy(settings, site)
    except vercel.DeployFailed as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None


app.include_router(private)
