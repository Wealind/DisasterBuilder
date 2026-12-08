#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 || $(hostname -s) != mybuildia-server || $# -lt 1 || $# -gt 2 ]]; then
    echo 'Usage on mybuildia-server: sudo bash deploy-disaster-builder.sh RELEASE.tar.gz [INITIAL_CATALOG.json]' >&2
    exit 1
fi

bundle=$(realpath -e "$1")
catalog=
if [[ $# -eq 2 ]]; then
    catalog=$(realpath -e "$2")
fi
root=/opt/mybuildia/disaster-builder
service=disaster-builder
exec 9>/run/lock/disaster-builder-deploy.lock
flock -n 9
getent passwd "$service" >/dev/null || useradd --system --user-group --home-dir "$root" --shell /usr/sbin/nologin "$service"
install -d -m 0755 /opt/mybuildia "$root" "$root/releases"

release=$(mktemp -d "$root/releases/$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
chmod 0755 "$release"
tar -xzf "$bundle" --no-same-owner --no-same-permissions -C "$release"
test -f "$release/app/main.py"
test -f "$release/data/amazon/products.json"
test -f "$release/data/amazon/selection.json"
python3 -m venv "$release/venv"
"$release/venv/bin/python" -m pip install --disable-pip-version-check --no-cache-dir -r "$release/requirements.txt"

if [[ ! -f $root/.env ]]; then
    if [[ -z $catalog ]]; then
        echo 'An initial catalog file is required for a new database.' >&2
        exit 1
    fi
    existing=$(runuser -u postgres -- psql -XAtq -d postgres -c "SELECT EXISTS (SELECT FROM pg_roles WHERE rolname='disaster_builder_app') OR EXISTS (SELECT FROM pg_database WHERE datname='disaster_builder')")
    if [[ $existing != f ]]; then
        echo 'The database or role already exists without a deployment environment file.' >&2
        exit 1
    fi
    password=$(openssl rand -hex 32)
    runuser -u postgres -- psql -X -v ON_ERROR_STOP=1 -q -d postgres <<SQL
CREATE ROLE disaster_builder_app LOGIN PASSWORD '$password';
CREATE DATABASE disaster_builder OWNER disaster_builder_app;
REVOKE ALL ON DATABASE disaster_builder FROM PUBLIC;
SQL
    env_file=$(mktemp "$root/.env.XXXXXX")
    printf 'DATABASE_URL=postgresql+psycopg://disaster_builder_app:%s@127.0.0.1:5432/disaster_builder\nPUBLIC_SITE_URL=https://disaster.mybuildia.com\n' "$password" > "$env_file"
    unset password
    chown root:"$service" "$env_file"
    chmod 0640 "$env_file"
    mv -T "$env_file" "$root/.env"
fi
ln -s "$root/.env" "$release/.env"

if [[ -n $catalog ]]; then
    install -m 0640 -o root -g "$service" "$catalog" "$release/.catalog-transfer.json"
    (
        trap 'rm -f "$release/.catalog-transfer.json"' EXIT
        cd "$release"
        runuser -u "$service" -- env PYTHONPATH="$release" venv/bin/python ops/catalog-transfer.py import .catalog-transfer.json
    )
fi

cat > /etc/systemd/system/disaster-builder.service <<'EOF'
[Unit]
Description=Disaster Builder
After=network.target postgresql@16-main.service
Requires=postgresql@16-main.service

[Service]
User=disaster-builder
Group=disaster-builder
WorkingDirectory=/opt/mybuildia/disaster-builder/current
EnvironmentFile=/opt/mybuildia/disaster-builder/.env
Environment=PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ExecStart=/opt/mybuildia/disaster-builder/current/venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
Restart=on-failure
RestartSec=3
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes

[Install]
WantedBy=multi-user.target
EOF

if [[ ! -e /etc/nginx/sites-available/disaster-builder ]]; then
    cat > /etc/nginx/sites-available/disaster-builder <<'EOF'
server {
    listen 127.0.0.1:8080;
    server_name disaster.mybuildia.com localhost 127.0.0.1;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $http_host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF
fi

ln -sfn /etc/nginx/sites-available/disaster-builder /etc/nginx/sites-enabled/disaster-builder
if [[ $(readlink /etc/nginx/sites-enabled/default || true) == /etc/nginx/sites-available/default ]]; then
    unlink /etc/nginx/sites-enabled/default
fi
nginx -t
systemctl reload nginx

previous=$(readlink "$root/current" || true)
switch_release() {
    ln -sfn "$1" "$root/.next"
    mv -Tf "$root/.next" "$root/current"
}
systemctl daemon-reload
systemctl enable "$service"
switch_release "$release"
if systemctl restart "$service" && curl --fail --silent --show-error --retry 12 --retry-delay 1 --retry-connrefused http://127.0.0.1:8080/health; then
    printf '\nActive release: %s\n' "$release"
else
    if [[ -n $previous ]]; then
        switch_release "$previous"
        systemctl restart "$service"
    else
        systemctl stop "$service"
    fi
    exit 1
fi
