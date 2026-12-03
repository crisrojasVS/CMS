from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import Category, Comment, Post, PostStatus, Role, User
from ..schemas import (
    AdminCommentOut,
    AdminPostIn,
    CategoryIn,
    CategoryOut,
    Page,
    PostOut,
    PostSummaryOut,
    StatsOut,
    UserOut,
    UserUpdateIn,
)
from ..security import require_admin
from ..services import (
    SORTS,
    apply_post_data,
    filter_posts,
    get_or_404,
    new_post,
    paginate,
    save_post,
    set_status,
    slugify,
)

router = APIRouter(prefix="/api/admin", tags=["Admin"], dependencies=[Depends(require_admin)])

NOT_FOUND = "Publicación no encontrada"


@router.get("/stats", response_model=StatsOut)
def stats(db: Session = Depends(get_db)):
    by_status = dict(db.execute(select(Post.status, func.count()).group_by(Post.status)).all())
    return StatsOut(
        total=sum(by_status.values()),
        published=by_status.get(PostStatus.PUBLISHED, 0),
        drafts=by_status.get(PostStatus.DRAFT, 0),
        pending=by_status.get(PostStatus.PENDING, 0),
        comments=db.scalar(select(func.count(Comment.id))),
        users=db.scalar(select(func.count(User.id))),
        last_published_at=db.scalar(
            select(Post.published_at)
            .where(Post.status == PostStatus.PUBLISHED)
            .order_by(Post.published_at.desc())
            .limit(1)
        ),
    )


# ---------- Publicaciones ----------
@router.get("/posts", response_model=Page[PostSummaryOut])
def list_posts(
    q: str | None = Query(None, max_length=100),
    category: str | None = None,
    tag: str | None = None,
    status_filter: PostStatus | None = Query(None, alias="status"),
    sort: str = Query("recent", pattern="^(recent|oldest|title)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(7, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = filter_posts(select(Post), q, category, tag)
    if status_filter:
        query = query.where(Post.status == status_filter)
    return paginate(db, query.order_by(*SORTS[sort]), page, page_size)


@router.get("/posts/{post_id}", response_model=PostOut)
def get_post(post_id: int, db: Session = Depends(get_db)):
    return get_or_404(db, Post, post_id, NOT_FOUND)


@router.post("/posts", response_model=PostOut, status_code=status.HTTP_201_CREATED)
def create_post(data: AdminPostIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    post = new_post(admin)
    apply_post_data(db, post, data)
    set_status(post, data.status)
    return save_post(db, post)


@router.put("/posts/{post_id}", response_model=PostOut)
def update_post(post_id: int, data: AdminPostIn, db: Session = Depends(get_db)):
    post = get_or_404(db, Post, post_id, NOT_FOUND)
    apply_post_data(db, post, data)
    set_status(post, data.status)
    return save_post(db, post)


@router.post("/posts/{post_id}/approve", response_model=PostOut)
def approve_post(post_id: int, db: Session = Depends(get_db)):
    post = get_or_404(db, Post, post_id, NOT_FOUND)
    set_status(post, PostStatus.PUBLISHED)
    return save_post(db, post)


@router.post("/posts/{post_id}/reject", response_model=PostOut)
def reject_post(post_id: int, db: Session = Depends(get_db)):
    """La publicación vuelve a borrador para que su autor la corrija."""
    post = get_or_404(db, Post, post_id, NOT_FOUND)
    set_status(post, PostStatus.DRAFT)
    return save_post(db, post)


@router.delete("/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(post_id: int, db: Session = Depends(get_db)):
    db.delete(get_or_404(db, Post, post_id, NOT_FOUND))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Comentarios (eliminar: DELETE /api/comments/{id}) ----------
@router.get("/comments", response_model=Page[AdminCommentOut])
def list_comments(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = (
        select(Comment)
        .options(joinedload(Comment.post))
        .order_by(Comment.created_at.desc(), Comment.id.desc())
    )
    result = paginate(db, query, page, page_size)
    for comment in result["items"]:
        comment.post_title = comment.post.title
        comment.post_slug = comment.post.slug
    return result


# ---------- Categorías ----------
def save_category(db: Session, category: Category, name: str) -> Category:
    category.name = name
    category.slug = slugify(name) or "categoria"
    db.add(category)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe una categoría con ese nombre") from None
    return category


@router.post("/categories", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(data: CategoryIn, db: Session = Depends(get_db)):
    return save_category(db, Category(), data.name)


@router.put("/categories/{category_id}", response_model=CategoryOut)
def update_category(category_id: int, data: CategoryIn, db: Session = Depends(get_db)):
    category = get_or_404(db, Category, category_id, "Categoría no encontrada")
    return save_category(db, category, data.name)


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: int, db: Session = Depends(get_db)):
    db.delete(get_or_404(db, Category, category_id, "Categoría no encontrada"))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Usuarios ----------
@router.get("/users", response_model=Page[UserOut])
def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return paginate(db, select(User).order_by(User.created_at.desc(), User.id.desc()), page, page_size)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserUpdateIn, db: Session = Depends(get_db)):
    user = get_or_404(db, User, user_id, "Usuario no encontrado")
    if user.role == Role.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No se puede bloquear a un administrador")
    user.is_active = data.is_active
    db.commit()
    return user
