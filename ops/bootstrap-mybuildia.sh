#!/usr/bin/env bash
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "Run as root on mybuildia-server." >&2
    exit 1
fi

. /etc/os-release
if [[ $ID != ubuntu || $VERSION_ID != 24.04 ]]; then
    echo "Expected Ubuntu 24.04 LTS." >&2
    exit 1
fi

swap_file=/swapfile
swap_bytes=2147483648
if [[ ! -e $swap_file ]]; then
    install -m 0600 /dev/null "$swap_file"
    fallocate -l "$swap_bytes" "$swap_file"
    mkswap "$swap_file"
fi
if [[ $(stat -c '%s' "$swap_file") != "$swap_bytes" || $(blkid -p -s TYPE -o value "$swap_file") != swap ]]; then
    echo "Existing $swap_file does not match the expected 2 GiB swap file." >&2
    exit 1
fi
chmod 0600 "$swap_file"
if ! swapon --noheadings --raw --show=NAME | grep -Fxq "$swap_file"; then
    swapon "$swap_file"
fi
if ! awk -v path="$swap_file" '$1 == path && $3 == "swap" { found = 1 } END { exit !found }' /etc/fstab; then
    printf '%s none swap sw 0 0\n' "$swap_file" >> /etc/fstab
fi
printf 'vm.swappiness = 10\n' > /etc/sysctl.d/60-mybuildia-memory.conf
sysctl -p /etc/sysctl.d/60-mybuildia-memory.conf

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get -y upgrade
apt-get install -y python3 python3-venv python3-pip postgresql-16 nginx curl ca-certificates

cat > /etc/postgresql/16/main/conf.d/60-mybuildia.conf <<'EOF'
listen_addresses = 'localhost'
max_connections = 25
shared_buffers = '128MB'
work_mem = '2MB'
maintenance_work_mem = '32MB'
effective_cache_size = '384MB'
EOF

sed -Ei 's/^worker_processes [^;]+;/worker_processes 1;/; s/worker_connections [0-9]+;/worker_connections 256;/' /etc/nginx/nginx.conf
printf 'server_tokens off;\n' > /etc/nginx/conf.d/60-mybuildia.conf
nginx -t
systemctl enable postgresql nginx
systemctl restart postgresql nginx
