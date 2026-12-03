# API de Métricas. El contexto de construcción es la raíz del repositorio.
FROM python:3.13-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/metrics-api
COPY metrics-api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY metrics-api/app ./app
RUN useradd --system --no-create-home app
USER app
EXPOSE 8002
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8002"]
