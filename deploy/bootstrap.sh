#!/bin/bash
# One-shot setup of a fresh Ubuntu server for Sarkhiaboon (test/demo or production).
# Run as root ON THE SERVER:
#   bash bootstrap.sh <domain> <email-for-ssl>
# e.g.
#   bash bootstrap.sh api.botiksarekhiabon.ir you@example.com
#
# It: updates the OS, enables the firewall (22/80/443), installs Docker (with an
# Iranian registry mirror), clones the project, writes .env with random secrets,
# gets the HTTPS certificate, starts everything, loads demo data and checks health.
# Safe to run again: existing .env and code are kept.
set -euo pipefail

DOMAIN="${1:-}"
EMAIL="${2:-}"
REPO="${REPO:-https://github.com/Davoadeivai/sarkhiaboon.git}"
DIR="${DIR:-/opt/sarkhiaboon}"
MIRROR="${DOCKER_MIRROR:-https://docker.arvancloud.ir}"

say()  { printf '\n\033[1;32m==> %s\033[0m\n' "$*"; }
fail() { printf '\n\033[1;31m!! %s\033[0m\n' "$*"; exit 1; }

[ "$(id -u)" = 0 ] || fail "باید با کاربر root اجرا شود."
[ -n "$DOMAIN" ] && [ -n "$EMAIL" ] || fail "استفاده: bash bootstrap.sh <دامنه> <ایمیل>   مثال: bash bootstrap.sh api.botiksarekhiabon.ir you@example.com"

say "1/8 به‌روزرسانی سیستم‌عامل"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get -y -o Dpkg::Options::=--force-confold upgrade
apt-get install -y git curl ufw dnsutils openssl

say "2/8 فایروال: فقط SSH، HTTP و HTTPS"
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

say "3/8 نصب Docker"
if ! command -v docker >/dev/null; then
  apt-get install -y docker.io docker-compose-v2 || apt-get install -y docker.io docker-compose-plugin
fi
mkdir -p /etc/docker
if [ ! -f /etc/docker/daemon.json ]; then
  printf '{ "registry-mirrors": ["%s"], "log-driver": "json-file", "log-opts": {"max-size": "20m", "max-file": "3"} }\n' "$MIRROR" > /etc/docker/daemon.json
fi
systemctl enable --now docker
systemctl restart docker
docker compose version >/dev/null || fail "docker compose نصب نشد."
docker pull -q redis:7-alpine >/dev/null || fail "دریافت ایمیج از Docker Hub/آینه ناموفق بود. آدرس آینه را از پشتیبانی بگیرید و با DOCKER_MIRROR=... دوباره اجرا کنید (فایل /etc/docker/daemon.json را هم پاک کنید)."

say "4/8 دریافت کد پروژه در $DIR"
if [ -d "$DIR/.git" ]; then
  git -C "$DIR" pull --ff-only
else
  git clone "$REPO" "$DIR" || fail "کلون مخزن ناموفق بود. اگر مخزن خصوصی است، بخش ۳ فایل docs/DEPLOY.md (Deploy key) را ببینید."
fi
cd "$DIR"
chmod +x deploy/*.sh

say "5/8 ساخت فایل .env"
if [ ! -f .env ]; then
  cp .env.example .env
  rand() { openssl rand -base64 48 | tr -dc 'A-Za-z0-9' | head -c "$1"; }
  setv() { sed -i "s|^$1=.*|$1=$2|" .env; }
  setv DOMAIN "$DOMAIN"
  setv LETSENCRYPT_EMAIL "$EMAIL"
  setv DJANGO_SECRET_KEY "$(rand 60)"
  setv DJANGO_ALLOWED_HOSTS "$DOMAIN,localhost"
  setv DJANGO_CSRF_TRUSTED_ORIGINS "https://$DOMAIN"
  setv PUBLIC_BASE_URL "https://$DOMAIN"
  setv POSTGRES_PASSWORD "$(rand 32)"
  setv PAYMENT_CALLBACK_URL "https://$DOMAIN/api/v1/orders/payment/callback/"
  # Sized for a small (2 vCPU / 4 GB / 35 GB) test server; raise after upgrading.
  setv GUNICORN_WORKERS 2
  setv CELERY_CONCURRENCY 2
  setv BACKUP_KEEP_DAYS 3
  chmod 600 .env
else
  echo ".env از قبل وجود دارد؛ دست نخورد."
fi

say "6/8 بررسی DNS"
IP=$(curl -4 -s --max-time 10 https://api.ipify.org || hostname -I | awk '{print $1}')
RESOLVED=$(dig +short A "$DOMAIN" | tail -1)
if [ "$RESOLVED" != "$IP" ]; then
  fail "دامنه‌ی $DOMAIN هنوز به IP این سرور ($IP) اشاره نمی‌کند (الان: ${RESOLVED:-هیچ}). در پنل DNS یک رکورد A بسازید: نام api ← $IP. بعد از فعال شدن، همین اسکریپت را دوباره اجرا کنید."
fi

say "7/8 گواهی HTTPS و اجرای سرویس‌ها (ساخت اولیه چند دقیقه طول می‌کشد)"
if ! docker volume ls -q | grep -q '_certs$' || ! ./deploy/prod.sh run --rm --entrypoint sh certbot -c "test -f /etc/letsencrypt/live/$DOMAIN/fullchain.pem && test ! -f /etc/letsencrypt/live/$DOMAIN/.dummy" 2>/dev/null; then
  ./deploy/init-ssl.sh
fi
./deploy/prod.sh up -d --build

say "8/8 داده‌ی نمونه و بررسی سلامت"
for i in $(seq 1 30); do
  ./deploy/prod.sh exec -T api python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health/')" 2>/dev/null && break
  sleep 5
done
./deploy/prod.sh exec -T api python manage.py seed_demo || true
curl -fsS "https://$DOMAIN/health/" && echo
./deploy/prod.sh ps

cat <<EOF

✅ تمام شد.
   سلامت سرور : https://$DOMAIN/health/
   پنل مدیریت : https://$DOMAIN/admin/
   مستندات API: https://$DOMAIN/api/docs/

قدم آخر — ساخت حساب مدیر پنل (شماره موبایل و رمز را خودتان وارد کنید):
   cd $DIR && ./deploy/prod.sh exec api python manage.py createsuperuser

یادآوری: اگر هنوز رمز root را عوض نکرده‌اید:  passwd
EOF
