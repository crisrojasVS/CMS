# API Builder (SolusBlog)

Recibe el contenido desde la API del CMS, genera el sitio con Astro (`../sitio`) y,
solo cuando se pulsa "Subir", lo publica en Vercel. La interfaz nunca la llama directamente.

## Correr en tu PC (PowerShell)

Primero el sitio (una sola vez, dentro de `sitio`, necesita Node 22 o superior):

```powershell
npm install
```

Después, dentro de `builder-api`:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.venv\Scripts\python -m uvicorn app.main:app --port 8001
```

`BUILDER_KEY` debe ser igual en `builder-api/.env` y en `cms-api/.env`.
En desarrollo puede quedar vacía en los dos.

## Subir a Vercel

1. Crea un token en <https://vercel.com/account/tokens>.
2. Pégalo en `VERCEL_TOKEN` dentro de `builder-api/.env` (no lo compartas ni lo subas a Git).
3. Pon en `VERCEL_PROJECT` el nombre del proyecto; si no existe, Vercel lo crea.
4. Reinicia el Builder.

## Rutas (piden la cabecera `X-Builder-Key`)

| Ruta | Qué hace |
|---|---|
| `GET /health` | Estado (sin clave) |
| `GET /status` | Si Vercel está configurado |
| `POST /builds` | Genera el sitio |
| `GET /builds/{id}/files/…` | Archivos para la vista previa |
| `POST /builds/{id}/deploy` | Sube ese sitio a Vercel |

## Pruebas

```powershell
.venv\Scripts\python -m pytest
```

Ejecutan Astro de verdad; Vercel se simula.
