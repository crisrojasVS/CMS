"""Rutas que no necesitan sesión."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Category, Comment, Post, PostStatus
from ..schemas import CategoryOut, CommentOut, LandingOut, Page, PostOut, PostSummaryOut
from ..services import filter_posts, paginate
from .landing import read_landing

router = APIRouter(prefix="/api", tags=["Público"])


def published_post(db: Session, slug: str) -> Post:
    post = db.scalar(select(Post).where(Post.slug == slug, Post.status == PostStatus.PUBLISHED))
    if post is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Publicación no encontrada")
    return post


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/posts", response_model=Page[PostSummaryOut])
def list_posts(
    q: str | None = Query(None, max_length=100),
    category: str | None = None,
    tag: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    query = select(Post).where(Post.status == PostStatus.PUBLISHED)
    query = filter_posts(query, q, category, tag).order_by(Post.published_at.desc(), Post.id.desc())
    return paginate(db, query, page, page_size)


@router.get("/posts/{slug}", response_model=PostOut)
def get_post(slug: str, db: Session = Depends(get_db)):
    return published_post(db, slug)


@router.get("/posts/{slug}/comments", response_model=list[CommentOut])
def list_comments(slug: str, db: Session = Depends(get_db)):
    post = published_post(db, slug)
    return db.scalars(
        select(Comment).where(Comment.post_id == post.id).order_by(Comment.created_at, Comment.id)
    ).all()


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).order_by(Category.name)).all()


@router.get("/landing", response_model=LandingOut)
def get_landing(db: Session = Depends(get_db)):
    return read_landing(db)
