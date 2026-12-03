# Despliegue: APIs y bases de datos en AWS EC2, páginas en Vercel

```
Interfaz (Vercel) ──HTTPS──> Caddy ──> CMS ──> PostgreSQL
Sitio Astro (Vercel) ─vistas─┘          ├──> Builder (Astro) ──> Vercel
                                        └──> Métricas ──> MongoDB
```

Todo lo de AWS corre en **una instancia** con Docker Compose. Solo Caddy está expuesto.

## 1. Instancia EC2

| Ajuste | Valor |
|---|---|
| Sistema | Ubuntu Server 24.04 LTS, **x86_64** |
| Tipo | `t3.small` (2 GB) con 2 GB de swap; `t3.medium` si falta memoria |
| Disco | 30 GB gp3 |
| Puertos de entrada | 80 y 443 desde cualquier lugar; 22 **solo desde tu IP** |
| IP | Elastic IP asociada, para que no cambie al reiniciar |

No abras 5432, 27017, 8000, 8001 ni 8002. La instancia, el disco y la IP pública tienen
costo: revisa los precios antes de crearlos.

## 2. Dominio (gratis)

El HTTPS necesita un nombre que apunte a la IP:

- **DuckDNS** (recomendado): crea un subdominio en <https://www.duckdns.org> y pon la Elastic IP.
- **sslip.io** (sin registro): para la IP `3.14.15.92` usa `3-14-15-92.sslip.io`.

## 3. Preparar el servidor

```bash
# Swap de 2 GB
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

# Docker y Compose
sudo apt-get update && sudo apt-get install -y git openssl
curl -fsSL https://get.docker.com -o get-docker.sh && sudo sh get-docker.sh
sudo usermod -aG docker "$USER"   # cierra la sesión SSH y vuelve a entrar

# Código (si el repositorio es privado, usa una deploy key de GitHub)
git clone https://github.com/crisrojasVS/CMS.git solusblog
cd solusblog/deploy
```

## 4. Configurar

```bash
sh generar-env.sh   # crea .env con las claves internas
nano .env           # completa el resto; lo hace la persona dueña de las claves
```

| Variable | Qué poner |
|---|---|
| `DOMAIN` | el dominio del paso 2, sin `https://` |
| `APP_URL`, `CORS_ORIGINS` | la URL de la interfaz en Vercel. Si aún no existe, pon una provisional como `https://solusblog-panel.vercel.app` y corrígela en el paso 7 |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | la cuenta de administrador |
| `VERCEL_TOKEN` | de <https://vercel.com/account/tokens> |
| `VERCEL_PROJECT` | nombre del proyecto **nuevo** del sitio público (`solusblog-sitio`). No uses uno que ya publique otra cosa: se reemplaza |

## 5. Levantar

```bash
docker compose config --quiet            # revisa que no falte nada
docker compose up -d --build
docker compose ps                        # todos "running" / "healthy"
curl -fsS https://TU-DOMINIO/api/health  # {"status":"ok"}
```

Si algo falla: `docker compose logs --tail=80 cms` (o `caddy`, `builder`, `metrics`,
`postgres`, `mongo`). Si Caddy no consigue el certificado, revisa el DNS y los puertos 80/443.

## 6. Vercel: dos proyectos nuevos

**Interfaz (panel).** Vive en su propio repositorio con el contenido de la carpeta `interfaz`.
En Vercel: *Add New → Project*, importa ese repositorio.

- Framework: **Vite**
- Variable de entorno: `VITE_API_URL=https://TU-DOMINIO` (sin `/api` ni `/` final)

**Sitio público (Astro).** No se importa a mano: se crea solo la primera vez que el
administrador pulsa **Generar** y después **Subir**, con el nombre de `VERCEL_PROJECT`.
Si Vercel pide iniciar sesión para verlo, revisa *Settings → Deployment Protection* del proyecto.

## 7. Cerrar el círculo

1. Copia la URL final de la interfaz en `APP_URL` y `CORS_ORIGINS` (`nano .env`).
2. `docker compose up -d`
3. Entra al panel, inicia sesión, **Generar**, revisa la vista previa y **Subir**.
4. Abre el sitio publicado y comprueba en el Dashboard que suben las visitas.

## Actualizar

```bash
cd ~/solusblog && git pull && cd deploy && docker compose up -d --build
```

## Copias de seguridad

```bash
docker compose exec -T postgres pg_dump -U cms cms | gzip > cms-$(date +%F).sql.gz
docker compose exec -T mongo sh -c 'mongodump --quiet --archive --gzip -u "$MONGO_INITDB_ROOT_USERNAME" -p "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin' > metricas-$(date +%F).gz
```

`docker compose down` conserva los datos. **`docker compose down -v` los borra.**
Cambiar `POSTGRES_PASSWORD` o `MONGO_PASSWORD` después del primer arranque no cambia la
contraseña ya guardada en la base.
