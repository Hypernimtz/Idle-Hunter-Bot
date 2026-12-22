#!/bin/bash
# Run Idle Hunter on this Raspberry Pi: install it, move the data off the hosting panel, and keep it
# updated. Safe to run again.
set -e

REPO="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE="$HOME/idle-deploy.env"

echo "Installing what the bot needs (a few minutes the first time)..."
sudo apt-get update
sudo apt-get install -y git python3 python3-venv
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))'; then
    echo "This Raspberry Pi OS is too old (the bot needs Python 3.12 or newer). Install the current one."
    exit 1
fi
[ -d "$REPO/.venv" ] || python3 -m venv "$REPO/.venv"
"$REPO/.venv/bin/python" -m pip install --quiet -r "$REPO/requirements.txt"

sudo timedatectl set-timezone UTC
sudo systemctl enable systemd-time-wait-sync.service 2>/dev/null || true
# If this Pi was only deploying to the panel before, that must stop: it would start the panel bot again.
sudo systemctl disable --now idle-deploy.timer 2>/dev/null || true

sudo tee /etc/systemd/system/idle-hunter.service >/dev/null <<EOF
[Unit]
Description=Idle Hunter Discord bot
Wants=network-online.target time-sync.target
After=network-online.target time-sync.target
ConditionPathExists=$REPO/idle_hunter.db
ConditionPathExists=$REPO/token.env
StartLimitIntervalSec=0

[Service]
User=$USER
WorkingDirectory=$REPO
Environment=PYTHONUNBUFFERED=1
ExecStart=$REPO/.venv/bin/python app.py
Restart=always
RestartSec=15
KillSignal=SIGINT
TimeoutStopSec=60

[Install]
WantedBy=multi-user.target
EOF

sudo tee /etc/systemd/system/idle-update.service >/dev/null <<EOF
[Unit]
Description=Update Idle Hunter from GitHub
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
User=$USER
ExecStart=$REPO/.venv/bin/python $REPO/tools/pi_deploy.py --self-update
EOF

sudo tee /etc/systemd/system/idle-update.timer >/dev/null <<EOF
[Unit]
Description=Look for Idle Hunter updates every 5 minutes

[Timer]
OnBootSec=3min
OnUnitInactiveSec=5min

[Install]
WantedBy=timers.target
EOF
sudo systemctl daemon-reload

if [ ! -f "$REPO/idle_hunter.db" ]; then
    echo
    echo "Now your data. This STOPS the bot on the panel and copies it here."
    echo "First, on GitHub: Settings > Secrets and variables > Actions > Variables, add PI_DEPLOY = true."
    echo "Without it, the next push would start the panel bot again and you'd have two running."
    read -rp "Added it? Type yes to move the bot now: " ANSWER
    if [ "$ANSWER" != "yes" ]; then
        echo "Nothing was moved. Run this script again when you're ready."
        exit 0
    fi
    if [ ! -s "$ENV_FILE" ]; then
        read -rsp "Paste your panel API key (it stays hidden), then press Enter: " KEY
        echo
        (umask 077; printf 'PANEL_API_KEY=%s\n' "$KEY" > "$ENV_FILE")
        unset KEY
    fi
    (set -a; . "$ENV_FILE"; "$REPO/.venv/bin/python" "$REPO/tools/pi_deploy.py" --migrate)
fi

sudo systemctl enable --now idle-hunter.service idle-update.timer
sleep 20
journalctl -u idle-hunter.service -n 30 --no-pager
echo
echo "Done. Watch the bot with:  journalctl -u idle-hunter -f"
