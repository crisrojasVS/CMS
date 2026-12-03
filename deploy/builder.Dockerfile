# API Builder (Python) más Node para ejecutar Astro. El contexto es la raíz del repositorio.
FROM node:22-bookworm-slim AS sitio
WORKDIR /srv/sitio
COPY sitio/package.json sitio/package-lock.json ./
COPY sitio/scripts ./scripts
# El "postinstall" copia las tipografías a public/fonts
RUN npm ci --no-audit --no-fund
COPY sitio ./

FROM python:3.13-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
COPY --from=sitio /usr/local/bin/node /usr/local/bin/node
WORKDIR /srv/builder-api
COPY builder-api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY builder-api/app ./app
RUN useradd --system --no-create-home app
# Astro escribe cachés dentro del proyecto, por eso el usuario es dueño de las dos carpetas.
COPY --from=sitio --chown=app /srv/sitio /srv/sitio
RUN mkdir builds && chown app builds
USER app
EXPOSE 8001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
