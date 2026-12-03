from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import Base, SessionLocal, engine
from .routers import admin, auth, community, landing, metrics, public, site
from .seed import seed


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db, get_settings())
    yield


settings = get_settings()
show_docs = settings.environment != "production"

app = FastAPI(
    title="SolusBlog · API del CMS",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if show_docs else None,
    redoc_url=None,
    openapi_url="/openapi.json" if show_docs else None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

for module in (public, auth, community, admin, landing, site, metrics):
    app.include_router(module.router)
app.include_router(site.preview)
app.include_router(metrics.public)
