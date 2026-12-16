# Deploying Picstract

How the production server is put together, and the commands to set it up. Written for Ubuntu with
the server prepared as in "Before you start", run as a user who may use `sudo`.

## How it fits together

```
browser ─ HTTPS ─> nginx (on the server itself)
                     ├─ /                 the built frontend    /opt/picstract/frontend/dist
                     ├─ /media/panels/    the drawings          /var/lib/picstract/media/panels
                     ├─ /static/          the admin's files     /var/lib/picstract/static
                     ├─ error pages       deploy/errors
                     └─ /api/, /admin/ ─> 127.0.0.1:8000 ─> Docker (compose.prod.yml)
                                                             ├─ web      Django + gunicorn
                                                             ├─ worker   Celery: the pipeline
                                                             ├─ postgres
                                                             ├─ redis
                                                             └─ grobid
```

nginx runs on the server and not in Docker, so it can also serve other sites, get certificates
from certbot, and write the access logs nginx-stats reads. Only `web` is reachable from outside
Docker, and only from the server itself.

| Path | What | Owner |
| --- | --- | --- |
| `/opt/picstract` | This repository | you |
| `/opt/picstract/.env`, `frontend/.env` | Settings and keys, never committed | you, `600` |
| `/var/lib/picstract/media`, `static` | Drawings and admin files, written by the containers | uid `10001` |
| Docker volume `picstract_postgres-data` | The database | Docker |
| `/var/backups/picstract` | Nightly backups, two weeks | root |

## Before you start

- A user with `sudo` and SSH keys, password logins off, `ufw` and the Hetzner firewall allowing
  ports 22, 80 and 443.
- Updates installed, a 2 GB swap file, and these packages:
  `sudo apt install -y docker.io docker-compose-v2 nginx certbot python3-certbot-nginx nodejs npm`.
  `node --version` must be 20.19 or newer.
- Your user in the `docker` group: `sudo usermod -aG docker $USER`, then log in again.
- `picstract.com` and `www.picstract.com` pointing at the server (an A record, and AAAA for IPv6).

## First install

### 1. The code

```bash
sudo mkdir /opt/picstract
sudo chown "$USER": /opt/picstract
git clone -b main https://github.com/g1eb/picstract.git /opt/picstract
cd /opt/picstract
```

### 2. Settings

```bash
cp .env.example .env
chmod 600 .env
nano .env
```

Change these, and leave the rest:

| Setting | Value |
| --- | --- |
| `DJANGO_SECRET_KEY` | the output of `openssl rand -hex 32` |
| `DEBUG` | `false` |
| `ALLOWED_HOSTS` | `picstract.com` |
| `CORS_ALLOWED_ORIGINS` | empty |
| `CSRF_TRUSTED_ORIGINS` | `https://picstract.com` |
| `POSTGRES_PASSWORD` | the output of another `openssl rand -hex 32` |
| `UPLOADS_PER_CLIENT_PER_DAY`, `MONTHLY_BUDGET_USD` | your limits |
| `UPLOADS_PAUSED` | `true` closes uploads by hand (the site stays up); apply with `docker compose -f compose.prod.yml up -d` |
| `ANTHROPIC_API_KEY` | your key |
| `TURNSTILE_SECRET_KEY` | Turnstile's **secret** key |

Database, Redis and GROBID addresses in `.env` are ignored here: `compose.prod.yml` sets them.

The frontend gets the **site** key only, which is public:

```bash
echo "VITE_TURNSTILE_SITE_KEY=<the site key>" > frontend/.env
```

### 3. Folders for the drawings and the admin's files

The containers run as uid 10001, and nginx reads what they write.

```bash
sudo install -d -o 10001 -g 10001 -m 755 /var/lib/picstract/media /var/lib/picstract/static
```

### 4. Start the app

```bash
docker compose -f compose.prod.yml up -d --build
docker compose -f compose.prod.yml ps
```

The first start downloads GROBID (about 2 GB) and takes a few minutes. Wait until every service
says `healthy`, or `running` for the worker. Then:

```bash
curl -s -H "Host: picstract.com" http://127.0.0.1:8000/api/papers/
```

prints `{"count":0,...}`. The `Host` header matters: Django answers only to the names in
`ALLOWED_HOSTS`. Make an admin login for `/admin/`:

```bash
docker compose -f compose.prod.yml exec web python manage.py createsuperuser
```

### 5. Build the frontend

```bash
cd frontend && npm ci && npm run build && cd ..
```

### 6. The certificate

certbot proves to Let's Encrypt that you control the domain, using nginx's default site for the
moment:

```bash
sudo certbot certonly --nginx -d picstract.com -d www.picstract.com --deploy-hook "systemctl reload nginx"
```

It renews by itself (`systemctl list-timers certbot.timer`), and reloads nginx after each renewal.

### 7. nginx

The log format nginx-stats reads. Open `/etc/nginx/nginx.conf` and, inside `http { ... }`, put
this **above** the `access_log` line, and add ` with_hints` to that line:

```nginx
log_format with_hints '$remote_addr - $remote_user [$time_local] '
                      '"$request" $status $body_bytes_sent '
                      '"$http_referer" "$http_user_agent" "$host" '
                      '"$http_sec_fetch_site" "$http_sec_fetch_dest"';

access_log /var/log/nginx/access.log with_hints;
```

Then the site, its three snippets, and off with the default site:

```bash
sudo cp deploy/nginx/picstract.conf /etc/nginx/sites-available/picstract
sudo cp deploy/nginx/picstract-headers.conf deploy/nginx/picstract-proxy.conf deploy/nginx/picstract-api-errors.conf /etc/nginx/snippets/
sudo ln -s /etc/nginx/sites-available/picstract /etc/nginx/sites-enabled/picstract
sudo rm /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
```

Open https://picstract.com.

### 8. Timers: forgetting uploaders and backups

```bash
sudo cp deploy/systemd/picstract-* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now picstract-forget.timer picstract-backup.timer
systemctl list-timers 'picstract-*'
```

Try a backup now:

```bash
sudo systemctl start picstract-backup && ls -l /var/backups/picstract
```

## Updating

```bash
cd /opt/picstract
git pull
docker compose -f compose.prod.yml up -d --build
cd frontend && npm ci && npm run build && cd ..
```

Database changes run by themselves when `web` starts. If anything in `deploy/nginx/` or
`deploy/systemd/` changed, copy it into place again as in steps 7 and 8.

## Looking after it

| To | Run |
| --- | --- |
| See what is running | `docker compose -f compose.prod.yml ps` |
| Follow the pipeline | `docker compose -f compose.prod.yml logs -f worker` |
| Follow Django | `docker compose -f compose.prod.yml logs -f web` |
| Restart the app | `docker compose -f compose.prod.yml restart web worker` |
| Redraw panels | `docker compose -f compose.prod.yml exec web python manage.py redraw_panels <slug>` |
| A Django shell | `docker compose -f compose.prod.yml exec web python manage.py shell` |
| nginx's errors | `sudo tail -f /var/log/nginx/error.log` |
| Memory | `free -h` and `docker stats --no-stream` |

### Restoring a backup

```bash
gunzip -c /var/backups/picstract/db-<date>.sql.gz | docker compose -f compose.prod.yml exec -T postgres sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'
sudo tar -xzf /var/backups/picstract/panels-<date>.tar.gz -C /var/lib/picstract/media
```

## Behind Cloudflare

To put Cloudflare's proxy (orange cloud) in front: set SSL/TLS to "Full (strict)" in Cloudflare,
then uncomment the `real_ip_header` and `set_real_ip_from` lines in the site file, with every
range from https://www.cloudflare.com/ips/. Without them, the logs, nginx-stats and the upload
limits see Cloudflare's addresses instead of visitors'.
