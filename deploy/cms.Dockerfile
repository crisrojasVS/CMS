# API del CMS. El contexto de construcción es la raíz del repositorio.
FROM python:3.13-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/cms-api
COPY cms-api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY cms-api/app ./app
RUN useradd --system --no-create-home app
USER app
EXPOSE 8000
# --forwarded-allow-ips="*": solo Caddy llega a este puerto y así se ve la IP real del visitante.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
