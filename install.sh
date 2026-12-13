#!/usr/bin/env bash
# Run from the extracted project folder on an Ubuntu 24.04 EC2 instance.
# Requires sudo, outbound package access, and pre-created /etc/smartscale.env.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f /etc/smartscale.env ]]; then echo 'Create /etc/smartscale.env from deploy/smartscale.env.example first.'; exit 1; fi
sudo apt-get update
sudo apt-get install -y nginx python3-venv
id smartscale >/dev/null 2>&1 || sudo useradd --system --home /opt/smartscale --shell /usr/sbin/nologin smartscale
sudo install -d /opt/smartscale /var/log/smartscale
sudo cp main.py storage.py requirements.txt /opt/smartscale/
sudo cp -r templates static /opt/smartscale/
sudo python3 -m venv /opt/smartscale/.venv
sudo /opt/smartscale/.venv/bin/pip install -r /opt/smartscale/requirements.txt
sudo chown -R root:root /opt/smartscale
sudo chmod 600 /etc/smartscale.env
sudo install -m 644 deploy/smartscale.service /etc/systemd/system/smartscale.service
sudo install -m 644 deploy/nginx.conf /etc/nginx/sites-available/smartscale
sudo rm -f /etc/nginx/sites-enabled/default
sudo ln -sfn /etc/nginx/sites-available/smartscale /etc/nginx/sites-enabled/smartscale
sudo nginx -t
sudo systemctl daemon-reload
sudo systemctl enable --now smartscale nginx
sudo systemctl restart smartscale nginx
curl --retry 8 --retry-delay 2 --retry-connrefused --fail http://127.0.0.1/health
