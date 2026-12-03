"""Consulta GraphQL: metricas(blogId, dias)."""

import strawberry

from . import store


@strawberry.type
class Dia:
    fecha: str
    visitas: int
    visitantes: int


@strawberry.type
class Pagina:
    slug: str
    visitas: int
    visitantes: int
    tiempo_promedio: int


@strawberry.type
class Metricas:
    visitas: int
    visitantes_unicos: int
    tiempo_promedio: int
    tiempo_total: int
    total_visitas: int
    total_visitantes: int
    # Cambio en % frente al periodo anterior; nulo si antes no hubo datos
    variacion_visitas: float | None
    variacion_visitantes: float | None
    por_dia: list[Dia]
    mas_vistas: list[Pagina]


def change(now: int, before: int) -> float | None:
    return round((now - before) / before * 100, 1) if before else None


def average(seconds: int, views: int) -> int:
    return round(seconds / views) if views else 0


@strawberry.type
class Query:
    @strawberry.field
    def metricas(self, blog_id: int = 1, dias: int = 7) -> Metricas:
        dias = min(max(dias, 1), 90)
        days = store.day_range(dias)
        match = {"blog_id": blog_id, "day": {"$in": days}}
        current = store.totals(match)
        previous = store.totals({"blog_id": blog_id, "day": {"$in": store.day_range(dias, offset=dias)}})
        everything = store.totals({"blog_id": blog_id})
        by_day = {row["key"]: row for row in store.grouped(match, "day")}
        posts = [row for row in store.grouped(match, "post_slug") if row["key"]]
        posts.sort(key=lambda r: (-r["views"], -r["visitors"], r["key"]))
        empty = {"views": 0, "visitors": 0}
        return Metricas(
            visitas=current["views"],
            visitantes_unicos=current["visitors"],
            tiempo_promedio=average(current["seconds"], current["views"]),
            tiempo_total=current["seconds"],
            total_visitas=everything["views"],
            total_visitantes=everything["visitors"],
            variacion_visitas=change(current["views"], previous["views"]),
            variacion_visitantes=change(current["visitors"], previous["visitors"]),
            por_dia=[
                Dia(fecha=day, visitas=by_day.get(day, empty)["views"], visitantes=by_day.get(day, empty)["visitors"])
                for day in days
            ],
            mas_vistas=[
                Pagina(slug=r["key"], visitas=r["views"], visitantes=r["visitors"], tiempo_promedio=average(r["seconds"], r["views"]))
                for r in posts[:10]
            ],
        )


schema = strawberry.Schema(query=Query)
