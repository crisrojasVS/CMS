"""API de Métricas: guarda las vistas en MongoDB y las consulta con GraphQL. Solo la usa el CMS."""

import logging
import secrets
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Response, status
from pydantic import BaseModel, Field, StringConstraints
from pymongo.errors import PyMongoError
from strawberry.fastapi import GraphQLRouter

from . import store
from .config import Settings, get_settings
from .graph import schema

log = logging.getLogger("uvicorn.error")
ClientId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9-]{8,64}$")]


class Event(BaseModel):
    blog_id: int = 1
    view_id: ClientId
    visitor_id: ClientId
    path: str = Field(max_length=300)
    post_slug: str | None = Field(None, max_length=220)
    seconds: int = Field(0, ge=0, le=3600)


def require_key(x_metrics_key: str = Header(""), settings: Settings = Depends(get_settings)):
    # Sin clave configurada (solo posible en desarrollo) no se pide.
    if settings.metrics_key and not secrets.compare_digest(x_metrics_key.encode(), settings.metrics_key.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Clave de métricas incorrecta")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        store.create_indexes()
    except PyMongoError as error:
        log.error("No se pudo conectar con MongoDB: %s", type(error).__name__)
    yield


show_docs = get_settings().environment != "production"
app = FastAPI(
    title="SolusBlog · API de Métricas",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if show_docs else None,
    redoc_url=None,
    openapi_url="/openapi.json" if show_docs else None,
)


@app.get("/health")
def health():
    try:
        store.views().estimated_document_count()
    except PyMongoError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "MongoDB no responde") from None
    return {"status": "ok"}


@app.post("/events", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_key)])
def create_event(event: Event):
    store.record(event.model_dump())
    return Response(status_code=status.HTTP_204_NO_CONTENT)


app.include_router(
    GraphQLRouter(schema, graphql_ide="graphiql" if show_docs else None),
    prefix="/graphql",
    dependencies=[Depends(require_key)],
)
