#!/bin/bash
# One-time setup on the Raspberry Pi: installs the deploy timer. Safe to run again.
set -e

REPO="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE="$HOME/idle-deploy.env"

if ! command -v git >/dev/null || ! command -v python3 >/dev/null; then
    sudo apt-get update && sudo apt-get install -y git python3
fi

if [ ! -s "$ENV_FILE" ]; then
    read -rsp "Paste your panel API key (it stays hidden), then press Enter: " KEY
    echo
    (umask 077; printf 'PANEL_API_KEY=%s\n' "$KEY" > "$ENV_FILE")
    unset KEY
fi

echo "Checking the key against the panel..."
if ! (set -a; . "$ENV_FILE"; python3 "$REPO/tools/pi_deploy.py" --check); then
    rm -f "$ENV_FILE"
    echo "That didn't work. Run this script again to enter the key again."
    exit 1
fi

sudo tee /etc/systemd/system/idle-deploy.service >/dev/null <<EOF
[Unit]
Description=Deploy Idle Hunter and back up its data
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
User=$USER
EnvironmentFile=$ENV_FILE
ExecStart=/usr/bin/python3 $REPO/tools/pi_deploy.py
EOF

sudo tee /etc/systemd/system/idle-deploy.timer >/dev/null <<EOF
[Unit]
Description=Run the Idle Hunter deployer every 5 minutes

[Timer]
OnBootSec=2min
OnUnitInactiveSec=5min

[Install]
WantedBy=timers.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now idle-deploy.timer

echo "Running it once now (the first run restarts the bot)..."
sudo systemctl start idle-deploy.service || true
journalctl -u idle-deploy.service -n 30 --no-pager
echo
echo "Done. Backups are kept in $HOME/idle-hunter-data"
