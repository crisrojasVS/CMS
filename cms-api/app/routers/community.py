"""Lo que hace un usuario con sesión: sus publicaciones y sus comentarios."""

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db, utcnow
from ..models import Comment, Post, PostStatus, Role, User
from ..schemas import CommentIn, CommentOut, Page, PostOut, PostSummaryOut, UserPostIn
from ..security import get_current_user
from ..services import SORTS, apply_post_data, get_or_404, new_post, paginate, save_post, set_status
from .public import published_post

router = APIRouter(prefix="/api", tags=["Usuario"])


def own_post(db: Session, post_id: int, user: User) -> Post:
    post = db.get(Post, post_id)
    # Se responde 404 para no revelar publicaciones ajenas.
    if post is None or post.author_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Publicación no encontrada")
    return post


def status_for(user: User) -> PostStatus:
    return PostStatus.PUBLISHED if user.role == Role.ADMIN else PostStatus.PENDING


@router.get("/me/posts", response_model=Page[PostSummaryOut])
def my_posts(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Post).where(Post.author_id == user.id).order_by(*SORTS["recent"])
    return paginate(db, query, page, page_size)


@router.get("/me/posts/{post_id}", response_model=PostOut)
def my_post(post_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return own_post(db, post_id, user)


@router.post("/me/posts", response_model=PostOut, status_code=status.HTTP_201_CREATED)
def create_my_post(data: UserPostIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    post = new_post(user)
    apply_post_data(db, post, data)
    set_status(post, status_for(user))
    return save_post(db, post)


@router.put("/me/posts/{post_id}", response_model=PostOut)
def update_my_post(
    post_id: int,
    data: UserPostIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = own_post(db, post_id, user)
    apply_post_data(db, post, data)
    # Si un usuario normal edita, vuelve a revisión.
    set_status(post, status_for(user))
    return save_post(db, post)


@router.delete("/me/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_post(post_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(own_post(db, post_id, user))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/posts/{slug}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def create_comment(
    slug: str,
    data: CommentIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    comment = Comment(post_id=published_post(db, slug).id, author_id=user.id, body=data.body)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


@router.put("/comments/{comment_id}", response_model=CommentOut)
def update_comment(
    comment_id: int,
    data: CommentIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    comment = get_or_404(db, Comment, comment_id, "Comentario no encontrado")
    if comment.author_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo puedes editar tus comentarios")
    comment.body = data.body
    comment.updated_at = utcnow()
    db.commit()
    return comment


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(comment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    comment = get_or_404(db, Comment, comment_id, "Comentario no encontrado")
    if comment.author_id != user.id and user.role != Role.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo puedes eliminar tus comentarios")
    db.delete(comment)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
