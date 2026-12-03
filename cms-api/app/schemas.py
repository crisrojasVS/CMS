from datetime import datetime
from typing import Annotated, Generic, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

from .models import PostStatus, Role


def _http_url(value: str) -> str:
    # Evita enlaces peligrosos como "javascript:..."
    if value and not value.lower().startswith(("http://", "https://")):
        raise ValueError("La URL debe empezar con http:// o https://")
    return value


def _link(value: str) -> str:
    if value.startswith("#") or (value.startswith("/") and not value.startswith("//")):
        return value
    return _http_url(value)


def _password(value: str) -> str:
    if len(value.encode()) > 72:
        raise ValueError("La contraseña es demasiado larga")
    return value


HttpUrlText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500), AfterValidator(_http_url)]
LinkText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500), AfterValidator(_link)]
Password = Annotated[str, StringConstraints(min_length=8), AfterValidator(_password)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Content = Annotated[str, StringConstraints(max_length=100_000)]
CommentBody = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


def _clean_tags(tags: list[str]) -> list[str]:
    cleaned: list[str] = []
    for tag in tags:
        tag = tag.strip().lstrip("#").lower()
        if not tag:
            continue
        if len(tag) > 30:
            raise ValueError("Cada etiqueta admite máximo 30 caracteres")
        if tag not in cleaned:
            cleaned.append(tag)
    if len(cleaned) > 10:
        raise ValueError("Máximo 10 etiquetas")
    return cleaned


Tags = Annotated[list[str], AfterValidator(_clean_tags)]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


# ---------- Usuarios ----------
class RegisterIn(BaseModel):
    name: Name
    email: EmailStr
    password: Password


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class UserOut(ORMModel):
    id: int
    name: str
    email: str
    role: Role
    is_active: bool
    created_at: datetime


class UserUpdateIn(BaseModel):
    is_active: bool


class AuthorOut(ORMModel):
    id: int
    name: str
    role: Role


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Categorías ----------
class CategoryIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]


class CategoryOut(ORMModel):
    id: int
    name: str
    slug: str


# ---------- Publicaciones ----------
class UserPostIn(BaseModel):
    """Lo que puede enviar un usuario normal: el estado lo decide el sistema."""

    title: Title
    summary: Summary = ""
    content: Content = ""
    cover_image_url: HttpUrlText | None = None
    category_id: int | None = None
    tags: Tags = []


class AdminPostIn(UserPostIn):
    slug: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    status: PostStatus = PostStatus.DRAFT


class PostSummaryOut(ORMModel):
    id: int
    title: str
    slug: str
    summary: str
    cover_image_url: str | None
    status: PostStatus
    category: CategoryOut | None
    tags: list[str]
    author: AuthorOut
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None

    @field_validator("tags", mode="before")
    @classmethod
    def tag_names(cls, value):
        return [getattr(tag, "name", tag) for tag in value]


class PostOut(PostSummaryOut):
    content: str


# ---------- Comentarios ----------
class CommentIn(BaseModel):
    body: CommentBody


class CommentOut(ORMModel):
    id: int
    post_id: int
    body: str
    author: AuthorOut
    created_at: datetime
    updated_at: datetime | None


class AdminCommentOut(CommentOut):
    post_title: str
    post_slug: str


# ---------- Landing ----------
class NavLink(BaseModel):
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    url: LinkText


class Hero(BaseModel):
    visible: bool = True
    badge: str = Field("Guías para Windows 11", max_length=60)
    title: str = Field("Soluciones rápidas a los errores más comunes de Windows", min_length=1, max_length=150)
    subtitle: str = Field("Guías paso a paso, probadas y explicadas con claridad.", max_length=300)
    search_placeholder: str = Field("Buscar un error, p. ej. 0x80070005", max_length=80)
    image_url: HttpUrlText = ""


class PostsSection(BaseModel):
    visible: bool = True
    title: str = Field("Últimas guías", max_length=80)
    limit: int = Field(6, ge=1, le=24)


class FeaturedSection(BaseModel):
    visible: bool = False
    title: str = Field("Guías destacadas", max_length=80)
    post_ids: list[int] = Field(default_factory=list, max_length=12)


class CategoriesSection(BaseModel):
    visible: bool = True
    title: str = Field("Categorías", max_length=80)


class AboutSection(BaseModel):
    visible: bool = True
    title: str = Field("Acerca de", max_length=80)
    text: str = Field(
        "SolusBlog reúne soluciones a los errores más comunes de Windows 11.", max_length=3000
    )
    image_url: HttpUrlText = ""


class Theme(BaseModel):
    primary_color: HexColor = "#22d3ee"
    secondary_color: HexColor = "#8b5cf6"


def _default_nav() -> list[NavLink]:
    return [
        NavLink(label="Inicio", url="/"),
        NavLink(label="Categorías", url="/#categorias"),
        NavLink(label="Acerca de", url="/#acerca"),
    ]


class Landing(BaseModel):
    site_name: str = Field("SolusBlog", min_length=1, max_length=40)
    nav: list[NavLink] = Field(default_factory=_default_nav, max_length=8)
    hero: Hero = Field(default_factory=Hero)
    latest: PostsSection = Field(default_factory=PostsSection)
    featured: FeaturedSection = Field(default_factory=FeaturedSection)
    categories: CategoriesSection = Field(default_factory=CategoriesSection)
    about: AboutSection = Field(default_factory=AboutSection)
    footer_text: str = Field("© SolusBlog", max_length=200)
    theme: Theme = Field(default_factory=Theme)


class LandingOut(Landing):
    updated_at: datetime | None = None


# ---------- Panel ----------
class StatsOut(BaseModel):
    total: int
    published: int
    drafts: int
    pending: int
    comments: int
    users: int
    last_published_at: datetime | None


# ---------- Sitio ----------
class BuildOut(ORMModel):
    build_id: str
    created_at: datetime
    posts_count: int
    pages: int
    seconds: float
    log: str
    deployed_at: datetime | None
    deploy_url: str | None
    deploy_state: str | None


class DeployIn(BaseModel):
    build_id: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]


class SiteStateOut(BaseModel):
    builder_online: bool
    vercel_configured: bool
    outdated: bool
    build: BuildOut | None
    last_deploy: BuildOut | None


ClientId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9-]{8,64}$")]


class ViewIn(BaseModel):
    """Aviso de una vista que envía el sitio público."""

    view_id: ClientId
    visitor_id: ClientId
    path: str = Field(max_length=300, pattern=r"^/")
    post_slug: str | None = Field(None, max_length=220)
    seconds: int = Field(0, ge=0, le=3600)


class DayMetrics(BaseModel):
    fecha: str
    visitas: int
    visitantes: int


class PageMetrics(BaseModel):
    slug: str
    titulo: str
    visitas: int
    visitantes: int
    tiempo_promedio: int


class MetricsOut(BaseModel):
    online: bool
    visitas: int = 0
    visitantes_unicos: int = 0
    tiempo_promedio: int = 0
    tiempo_total: int = 0
    total_visitas: int = 0
    total_visitantes: int = 0
    variacion_visitas: float | None = None
    variacion_visitantes: float | None = None
    por_dia: list[DayMetrics] = []
    mas_vistas: list[PageMetrics] = []
