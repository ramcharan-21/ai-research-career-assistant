#!/usr/bin/env bash
set -euo pipefail

# Bootstrap Ubuntu 22.04/24.04 VM (Oracle Cloud Always Free Ampere A1 or x86 VM)
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg ufw docker.io docker-compose-v2 git

sudo systemctl enable --now docker
sudo usermod -aG docker "$USER" || true

# Firewall: SSH (22), HTTP (80), HTTPS (443) only
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable

echo "VM firewall and Docker setup complete."
echo "Next:"
echo "  1. Open TCP 80 and 443 in Oracle Cloud VCN Subnet Security List."
echo "  2. Clone https://github.com/ramcharan-21/ai-research-career-assistant.git"
echo "  3. Configure .env.docker with PUBLIC_DOMAIN, strong passwords, JWT_SECRET_KEY, and GOOGLE_API_KEY."
echo "  4. Run: docker compose -f deploy/docker-compose.cloud.yml --env-file .env.docker up -d --build --wait"

