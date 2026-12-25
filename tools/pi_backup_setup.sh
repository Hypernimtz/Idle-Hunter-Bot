#!/bin/bash
# Set up an upload, twice a day, of the bot's data to a private GitHub repository. Safe to run again.
set -e

REPO="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE="$HOME/idle-backup.env"
KEY="$HOME/.ssh/idle_backup"
DEFAULT="Hypernimtz/Idle-Hunter-Backup"

echo "First make a new PRIVATE repository on https://github.com/new (no README, no .gitignore)."
read -rp "Its name [$DEFAULT]: " NAME
NAME="${NAME:-$DEFAULT}"

mkdir -p "$HOME/.ssh" && chmod 700 "$HOME/.ssh"
[ -f "$KEY" ] || ssh-keygen -q -t ed25519 -N "" -C idle-backup -f "$KEY"

echo
echo "Now open https://github.com/$NAME/settings/keys and choose 'Add deploy key'."
echo "Title: raspberry pi. Tick 'Allow write access'. Paste this line as the key:"
echo
cat "$KEY.pub"
echo
read -rp "Press Enter once you've added it..."

printf 'BACKUP_REPO=%s\n' "$NAME" > "$ENV_FILE"
echo "Uploading the first backup..."
BACKUP_REPO="$NAME" /usr/bin/python3 "$REPO/tools/pi_backup.py"

sudo tee /etc/systemd/system/idle-backup.service >/dev/null <<EOF
[Unit]
Description=Upload Idle Hunter's data to the private backup repository
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
User=$USER
EnvironmentFile=$ENV_FILE
ExecStart=/usr/bin/python3 $REPO/tools/pi_backup.py
Restart=on-failure
RestartSec=30min
EOF

sudo tee /etc/systemd/system/idle-backup.timer >/dev/null <<EOF
[Unit]
Description=Upload an Idle Hunter backup twice a day

[Timer]
# Not midnight: that is when the lottery is drawn.
OnCalendar=*-*-* 04,16:30:00 UTC
Persistent=true

[Install]
WantedBy=timers.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable idle-backup.timer
sudo systemctl restart idle-backup.timer
echo "Done. A new backup goes up twice a day."
echo "token.env is NOT in it. Keep a copy of that file somewhere safe, such as a password manager."
