"""Vistas guardadas en MongoDB: un documento por cada página abierta."""

from datetime import datetime, timedelta, timezone
from functools import lru_cache

from pymongo import ASCENDING, MongoClient

from .config import get_settings


@lru_cache
def views():
    settings = get_settings()
    if settings.mongo_url.startswith("mongomock"):
        import mongomock

        client = mongomock.MongoClient()
    else:
        client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=3000, tz_aware=True)
    return client[settings.mongo_db]["views"]


def create_indexes() -> None:
    views().create_index([("view_id", ASCENDING)], unique=True)
    views().create_index([("blog_id", ASCENDING), ("day", ASCENDING)])


def record(event: dict) -> None:
    """La misma vista llega varias veces; se conserva el tiempo más alto."""
    now = datetime.now(timezone.utc)
    views().update_one(
        {"view_id": event["view_id"]},
        {
            "$setOnInsert": {
                "blog_id": event["blog_id"],
                "visitor_id": event["visitor_id"],
                "path": event["path"],
                "post_slug": event["post_slug"],
                "day": now.date().isoformat(),
                "created_at": now,
            },
            "$max": {"seconds": event["seconds"]},
        },
        upsert=True,
    )


def totals(match: dict) -> dict:
    """Vistas, visitantes distintos y tiempo de las vistas que cumplen el filtro."""
    rows = list(
        views().aggregate(
            [
                {"$match": match},
                {"$group": {"_id": None, "views": {"$sum": 1}, "seconds": {"$sum": "$seconds"}, "visitors": {"$addToSet": "$visitor_id"}}},
            ]
        )
    )
    if not rows:
        return {"views": 0, "visitors": 0, "seconds": 0}
    return {"views": rows[0]["views"], "visitors": len(rows[0]["visitors"]), "seconds": rows[0]["seconds"]}


def grouped(match: dict, field: str) -> list[dict]:
    rows = views().aggregate(
        [
            {"$match": match},
            {"$group": {"_id": f"${field}", "views": {"$sum": 1}, "seconds": {"$sum": "$seconds"}, "visitors": {"$addToSet": "$visitor_id"}}},
        ]
    )
    return [{"key": r["_id"], "views": r["views"], "visitors": len(r["visitors"]), "seconds": r["seconds"]} for r in rows]


def day_range(days: int, offset: int = 0) -> list[str]:
    """Los últimos `days` días (UTC), del más antiguo al más reciente."""
    end = datetime.now(timezone.utc).date() - timedelta(days=offset)
    return [(end - timedelta(days=n)).isoformat() for n in range(days - 1, -1, -1)]
