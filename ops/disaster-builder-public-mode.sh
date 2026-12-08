#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 || $(hostname -s) != mybuildia-server || $# -ne 1 ]]; then
    echo 'Usage on mybuildia-server: sudo disaster-builder-public-mode live|maintenance' >&2
    exit 1
fi
case "$1" in
    live) mode=app ;;
    maintenance) mode=maintenance ;;
    *) exit 1 ;;
esac

exec 9>/run/lock/disaster-builder-deploy.lock
flock -w 120 9
site=/etc/nginx/sites-available/disaster-builder-public
marker='^[[:space:]]*include /etc/nginx/snippets/disaster-builder-(app|maintenance)\.conf;$'
if [[ $(grep -Ec "$marker" "$site") -ne 1 ]]; then
    echo 'Expected exactly one Disaster Builder mode include.' >&2
    exit 1
fi

if [[ $mode == app ]]; then
    curl --fail --silent --show-error http://127.0.0.1:8080/health
    printf '\n'
    cat > /etc/nginx/snippets/disaster-builder-app.conf <<'EOF'
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
EOF
fi

previous=$(mktemp /etc/nginx/sites-available/.disaster-builder-previous.XXXXXXXX)
next=$(mktemp /etc/nginx/sites-available/.disaster-builder-next.XXXXXXXX)
trap 'rm -f -- "$previous" "$next"' EXIT
cp -p -- "$site" "$previous"
cp -p -- "$site" "$next"
sed -E "s#$marker#    include /etc/nginx/snippets/disaster-builder-$mode.conf;#" "$previous" > "$next"
mv -Tf -- "$next" "$site"
if ! nginx -t || ! systemctl reload nginx; then
    mv -Tf -- "$previous" "$site"
    nginx -t && systemctl reload nginx
    exit 1
fi
printf 'Disaster Builder public mode: %s\n' "$1"
