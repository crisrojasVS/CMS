"""Vistas del sitio público (entrada) y analíticas del panel (salida)."""

import time

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import metrics_client
from ..database import get_db
from ..models import Post, PostStatus
from ..schemas import MetricsOut, ViewIn
from ..security import require_admin

BLOG_ID = 1
MAX_BODY = 1024

public = APIRouter(prefix="/api/metrics", tags=["Métricas"])
router = APIRouter(prefix="/api/admin", tags=["Admin · Métricas"], dependencies=[Depends(require_admin)])

QUERY = """query ($blog: Int!, $days: Int!) {
  metricas(blogId: $blog, dias: $days) {
    visitas visitantes_unicos: visitantesUnicos tiempo_promedio: tiempoPromedio tiempo_total: tiempoTotal
    total_visitas: totalVisitas total_visitantes: totalVisitantes
    variacion_visitas: variacionVisitas variacion_visitantes: variacionVisitantes
    por_dia: porDia { fecha visitas visitantes }
    mas_vistas: masVistas { slug visitas visitantes tiempo_promedio: tiempoPromedio }
  }
}"""


class RateLimiter:
    """Máximo de avisos por dirección en cada ventana (en memoria)."""

    def __init__(self, limit: int = 120, window_seconds: int = 60):
        self.limit = limit
        self.window = window_seconds
        self.started = 0.0
        self.counts: dict[str, int] = {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        if now - self.started >= self.window:
            self.started, self.counts = now, {}
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key] <= self.limit


limiter = RateLimiter()


# El sitio usa navigator.sendBeacon con texto plano: así el navegador no pide permiso CORS previo.
@public.post("/events", status_code=status.HTTP_204_NO_CONTENT)
async def receive_view(request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    if not limiter.allow(request.client.host if request.client else "?"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Demasiados avisos")
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY:
            raise HTTPException(413, "Aviso demasiado grande")
    try:
        view = ViewIn.model_validate_json(body)
    except ValidationError:
        raise HTTPException(422, "Aviso no válido") from None
    event = view.model_dump()
    # Solo cuentan como guía las publicaciones que existen de verdad.
    if view.post_slug and not db.scalar(
        select(Post.id).where(Post.slug == view.post_slug, Post.status == PostStatus.PUBLISHED)
    ):
        event["post_slug"] = None
    tasks.add_task(metrics_client.send_event, {**event, "blog_id": BLOG_ID})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/metrics", response_model=MetricsOut)
def site_metrics(days: int = Query(7, ge=1, le=90), db: Session = Depends(get_db)):
    data = metrics_client.query(QUERY, {"blog": BLOG_ID, "days": days})
    if data is None:
        return MetricsOut(online=False)
    metrics = data["metricas"]
    slugs = [page["slug"] for page in metrics["mas_vistas"]]
    titles = dict(db.execute(select(Post.slug, Post.title).where(Post.slug.in_(slugs))).all())
    for page in metrics["mas_vistas"]:
        page["titulo"] = titles.get(page["slug"], page["slug"])
    return MetricsOut(online=True, **metrics)
