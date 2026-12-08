#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 || $# -ne 0 || $(hostname -s) != mybuildia-server ]]; then
    exit 1
fi

exec 9>/run/lock/disaster-builder-deploy.lock
flock -w 120 9
root=/opt/mybuildia/disaster-builder/current
state=/var/lib/disaster-builder/product-refresh
install -d -m 0750 -o root -g disaster-builder "$state"
install -d -m 0750 -o disaster-builder -g disaster-builder "$state/logs"
incoming=$(mktemp "$state/package.XXXXXXXX.json")
trap 'rm -f -- "$incoming"' EXIT
head -c 10485761 > "$incoming"
if [[ $(stat -c '%s' "$incoming") -gt 10485760 ]]; then
    echo 'Product refresh package exceeds 10 MiB.' >&2
    exit 1
fi
chown root:disaster-builder "$incoming"
chmod 0640 "$incoming"
cd "$root"
for action in check apply; do
    runuser -u disaster-builder -- env PYTHONDONTWRITEBYTECODE=1 \
        venv/bin/python -m app.import_amazon_products "--refresh-$action" "$incoming" \
        --refresh-log "$state/logs/product-refresh.log"
done
