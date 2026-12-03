# SolusBlog (backend)

CMS de guías de errores de Windows 11. Responde en español y de forma sencilla.

| Carpeta | Qué es | Puerto |
|---|---|---|
| `cms-api` | FastAPI + PostgreSQL. Única API pública | 8000 |
| `builder-api` | FastAPI que ejecuta Astro y sube el sitio a Vercel | 8001 (interno) |
| `metrics-api` | FastAPI + GraphQL + MongoDB | 8002 (interno) |
| `sitio` | Plantilla Astro del sitio público | — |
| `deploy` | Docker Compose, Caddy y guía de despliegue | — |

La interfaz (React) está en otro repositorio.

## Tarea de despliegue en AWS EC2

Sigue `deploy/README.md` en orden. Reglas:

1. **Pregunta antes** de crear o cambiar recursos de AWS (cuestan dinero), de abrir puertos
   y de subir algo a Vercel o GitHub.
2. **Secretos:** no los muestres, no los escribas en el repositorio ni en comandos, y no
   imprimas `deploy/.env` (`cat`, `docker compose config` sin `--quiet`, `docker inspect`, `env`).
   `ADMIN_PASSWORD` y `VERCEL_TOKEN` los escribe la persona usuaria en el servidor.
3. No publiques los puertos de las bases de datos ni de las APIs internas.
4. No ejecutes `docker compose down -v` ni borres volúmenes: ahí están los datos.
5. En Vercel usa proyectos nuevos; no reutilices ni sobrescribas los existentes.
6. Termina comprobando: `docker compose ps`, `https://DOMINIO/api/health`, inicio de sesión,
   Generar, Subir y que las visitas aparecen en el Dashboard. Informa con honestidad lo que falle.

**Estado:** las pruebas de cada API pasan en Windows. La configuración de Docker todavía no
se ha construido ni ejecutado, y PostgreSQL y MongoDB reales no se han probado: el primer
`docker compose up` es esa prueba. Si hay que corregir algo, hazlo en el código y cuéntalo.

## Pruebas

En cada API: crear `.venv`, instalar `requirements-dev.txt` y correr `python -m pytest`.
Las de `builder-api` necesitan Node 22+ y `npm install` en `sitio`.
