#!/bin/sh
# Crea deploy/.env con claves internas aleatorias. No imprime ningún secreto ni sobrescribe.
set -eu
cd "$(dirname "$0")"

if [ -e .env ]; then
  echo "Ya existe deploy/.env; no se cambia."
  exit 0
fi

umask 077
cp .env.example .env
for name in POSTGRES_PASSWORD MONGO_PASSWORD JWT_SECRET BUILDER_KEY METRICS_KEY; do
  value=$(openssl rand -hex 32)
  sed -i "s|^$name=.*|$name=$value|" .env
done

echo "Creado deploy/.env. Completa DOMAIN, APP_URL, CORS_ORIGINS, ADMIN_EMAIL,"
echo "ADMIN_PASSWORD y VERCEL_TOKEN con:  nano .env"
