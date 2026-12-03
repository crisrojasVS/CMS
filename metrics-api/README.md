# API de Métricas (SolusBlog)

FastAPI + GraphQL + MongoDB. El sitio público avisa a la API del CMS y esta reenvía
aquí cada vista. La interfaz nunca la llama directamente.

## Correr en tu PC (PowerShell, dentro de `metrics-api`)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.venv\Scripts\python -m uvicorn app.main:app --port 8002
```

Sin MongoDB instalado, pon `MONGO_URL=mongomock://` en `.env` (los datos se pierden al apagar).
`METRICS_KEY` debe ser igual en `metrics-api/.env` y en `cms-api/.env`.

## Qué mide

- Vistas del sitio y visitantes distintos (un identificador aleatorio por navegador; no se guarda la IP).
- Tiempo con la página visible.
- Guías más vistas y por cuántos visitantes.

## Consulta de ejemplo

```graphql
{ metricas(blogId: 1, dias: 7) { visitas visitantesUnicos tiempoPromedio masVistas { slug visitas visitantes } } }
```

## Pruebas

```powershell
.venv\Scripts\python -m pytest
```
