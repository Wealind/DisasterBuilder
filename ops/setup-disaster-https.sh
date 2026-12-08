#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 || $(hostname -s) != mybuildia-server ]]; then
    echo 'Run as root on mybuildia-server.' >&2
    exit 1
fi

domain=disaster.mybuildia.com
site=/etc/nginx/sites-available/disaster-builder-public
maintenance=/etc/nginx/snippets/disaster-builder-maintenance.conf
webroot=/var/www/disaster-builder-acme
public_root=/var/www/disaster-builder-public
certificate=/etc/letsencrypt/live/$domain

if ! command -v certbot >/dev/null; then
    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y certbot
fi

install -d -m 0755 "$public_root" "$webroot/.well-known/acme-challenge"
cat > "$public_root/maintenance.html" <<'EOF'
<!doctype html>
<html lang="ja">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="robots" content="noindex, nofollow">
    <title>公開準備中｜Disaster Builder</title>
    <style>
        body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: #f3f6f0; color: #203b35; font: 1rem system-ui, sans-serif; }
        main { width: min(30rem, 80vw); padding: 2rem; box-sizing: border-box; border: 1px solid #dfe7dc; border-radius: 1rem; background: #fff; text-align: center; }
        h1 { font-size: clamp(1.5rem, 5vw, 2rem); }
    </style>
</head>
<body>
    <main>
        <h1>Disaster Builder</h1>
        <p>ただいま公開準備中です。</p>
    </main>
</body>
</html>
EOF

cat > "$maintenance" <<'EOF'
    add_header X-Robots-Tag "noindex, nofollow" always;
    add_header Cache-Control "no-store" always;
    add_header Retry-After "3600" always;
    error_page 503 /maintenance.html;

    location = /maintenance.html {
        internal;
        root /var/www/disaster-builder-public;
    }

    location / {
        return 503;
    }
EOF

write_http() {
    cat <<'EOF'
server {
    listen 80 default_server;
    server_name _;
    return 444;
}

server {
    listen 80;
    server_name disaster.mybuildia.com;

    location ^~ /.well-known/acme-challenge/ {
        root /var/www/disaster-builder-acme;
        default_type text/plain;
        try_files $uri =404;
    }
EOF
    if [[ $1 == redirect ]]; then
        cat <<'EOF'

    location / {
        return 301 https://disaster.mybuildia.com$request_uri;
    }
EOF
    else
        printf '\n    include %s;\n' "$maintenance"
    fi
    printf '}\n'
}

activate_site() {
    ln -sfn "$site" /etc/nginx/sites-enabled/disaster-builder-public
    nginx -t
    systemctl reload nginx
}

if [[ ! -s $certificate/fullchain.pem || ! -s $certificate/privkey.pem ]]; then
    write_http maintenance > "$site"
    activate_site
fi

certbot certonly --webroot --webroot-path "$webroot" --domain "$domain" --cert-name "$domain" \
    --non-interactive --agree-tos --register-unsafely-without-email --keep-until-expiring

{
    write_http redirect
    cat <<'EOF'

server {
    listen 443 ssl default_server;
    server_name _;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_reject_handshake on;
}

server {
    listen 443 ssl;
    server_name disaster.mybuildia.com;
    ssl_certificate /etc/letsencrypt/live/disaster.mybuildia.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/disaster.mybuildia.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    include /etc/nginx/snippets/disaster-builder-maintenance.conf;
}
EOF
} > "$site"
activate_site

install -d -m 0755 /etc/letsencrypt/renewal-hooks/deploy
cat > /etc/letsencrypt/renewal-hooks/deploy/50-disaster-builder-nginx <<'EOF'
#!/bin/sh
set -eu
[ "${RENEWED_LINEAGE:-}" = /etc/letsencrypt/live/disaster.mybuildia.com ] || exit 0
/usr/sbin/nginx -t -q
/usr/bin/systemctl reload nginx
EOF
chmod 0755 /etc/letsencrypt/renewal-hooks/deploy/50-disaster-builder-nginx
systemctl enable --now certbot.timer
