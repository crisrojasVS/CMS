# API del CMS (SolusBlog)

FastAPI + PostgreSQL. Usuarios, publicaciones, comentarios, categorías y landing.

## Correr en tu PC (PowerShell, dentro de `cms-api`)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Edita `.env`: pon `ADMIN_EMAIL`, `ADMIN_PASSWORD` y, mientras no tengas Docker,
`DATABASE_URL=sqlite:///./cms.db`.

```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

Documentación para probar la API: <http://127.0.0.1:8000/docs> (desactivada en producción).

Para "Generar" y "Subir" también debe estar corriendo `builder-api` (puerto 8001),
y para las analíticas `metrics-api` (puerto 8002).

## Pruebas

```powershell
.venv\Scripts\python -m pytest
```

## Rutas

| Quién | Rutas |
|---|---|
| Cualquiera | `GET /api/health`, `/api/posts`, `/api/posts/{slug}`, `/api/posts/{slug}/comments`, `/api/categories`, `/api/landing` |
| Sesión | `POST /api/auth/register`, `/api/auth/login`, `GET /api/auth/me` |
| Usuario | `/api/me/posts` (crear, editar, borrar), `POST /api/posts/{slug}/comments`, `PUT` y `DELETE /api/comments/{id}` |
| Admin | `/api/admin/stats`, `/posts` (+ `/approve`, `/reject`), `/comments`, `/categories`, `/users`, `/landing`, `/site`, `POST /build`, `POST /deploy` |
| Métricas | `POST /api/metrics/events` (lo usa el sitio), `GET /api/admin/metrics?days=7` (admin) |
| Vista previa | `GET /api/preview/{build_id}/…` (identificador aleatorio, página aislada) |

La sesión se envía en la cabecera `Authorization: Bearer <token>`.

Las tablas se crean solas al arrancar. Todavía no hay migraciones: si cambia la
estructura de una tabla existente, habrá que migrarla.
