"""Lógica compartida entre las rutas."""

import re
import unicodedata

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .database import utcnow
from .models import Category, Post, PostStatus, Tag, User
from .schemas import AdminPostIn, UserPostIn


def slugify(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")[:200].strip("-")


def unique_slug(db: Session, wanted: str, post_id: int | None = None) -> str:
    base = slugify(wanted) or "publicacion"
    slug, number = base, 2
    while True:
        query = select(Post.id).where(Post.slug == slug)
        if post_id is not None:
            query = query.where(Post.id != post_id)
        if db.scalar(query) is None:
            return slug
        slug, number = f"{base}-{number}", number + 1


def get_or_404(db: Session, model, item_id: int, message: str):
    item = db.get(model, item_id)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, message)
    return item


def resolve_tags(db: Session, names: list[str]) -> list[Tag]:
    if not names:
        return []
    existing = {t.name: t for t in db.scalars(select(Tag).where(Tag.name.in_(names)))}
    tags = []
    for name in names:
        tag = existing.get(name)
        if tag is None:
            tag = Tag(name=name)
            db.add(tag)
        tags.append(tag)
    return tags


def apply_post_data(db: Session, post: Post, data: UserPostIn) -> None:
    if data.category_id is not None and db.get(Category, data.category_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La categoría no existe")
    # El slug solo cambia si el admin lo pide o si la publicación es nueva,
    # para no romper enlaces ya compartidos.
    wanted_slug = data.slug if isinstance(data, AdminPostIn) else None
    if wanted_slug:
        post.slug = unique_slug(db, wanted_slug, post.id)
    elif not post.slug:
        post.slug = unique_slug(db, data.title, post.id)
    post.title = data.title
    post.summary = data.summary
    post.content = data.content
    post.cover_image_url = data.cover_image_url or None
    post.category_id = data.category_id
    post.tags = resolve_tags(db, data.tags)
    post.updated_at = utcnow()


def set_status(post: Post, new_status: PostStatus) -> None:
    post.status = new_status
    if new_status == PostStatus.PUBLISHED and post.published_at is None:
        post.published_at = utcnow()


def save_post(db: Session, post: Post) -> Post:
    db.add(post)
    db.commit()
    db.refresh(post)
    return post


def new_post(author: User) -> Post:
    return Post(author_id=author.id, slug="")


def contains(column, text: str):
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return column.ilike(f"%{escaped}%", escape="\\")


def filter_posts(query, q: str | None, category: str | None, tag: str | None):
    if q and q.strip():
        text = q.strip()
        query = query.where(
            or_(contains(Post.title, text), contains(Post.summary, text), contains(Post.content, text))
        )
    if category:
        query = query.where(Post.category.has(Category.slug == category))
    if tag:
        query = query.where(Post.tags.any(Tag.name == tag.strip().lstrip("#").lower()))
    return query


def paginate(db: Session, query, page: int, page_size: int) -> dict:
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    items = db.scalars(query.limit(page_size).offset((page - 1) * page_size)).unique().all()
    return {"items": items, "total": total, "page": page, "page_size": page_size}


SORTS = {
    "recent": (Post.updated_at.desc(), Post.id.desc()),
    "oldest": (Post.updated_at.asc(), Post.id.asc()),
    "title": (Post.title.asc(), Post.id.asc()),
}
