#!/usr/bin/env bash
set -euo pipefail

# Bootstrap Ubuntu VM for Azure for Students Option A (1 GiB RAM + 2 GB SSD swap)
if [ ! -f /swapfile ]; then
    sudo fallocate -l 2G /swapfile
    sudo chmod 600 /swapfile
    sudo mkswap /swapfile
    sudo swapon /swapfile
    echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
    sudo sysctl -w vm.swappiness=20
    echo 'vm.swappiness=20' | sudo tee -a /etc/sysctl.d/99-swap.conf >/dev/null
fi

sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg ufw docker.io docker-compose-v2 git postgresql-client

sudo systemctl enable --now docker
sudo usermod -aG docker "$USER" || true

# Firewall: SSH (22), HTTP (80), HTTPS (443) only
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable

echo "Azure 1 GiB VM swap (2 GB), Docker, and UFW setup complete."

