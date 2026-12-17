#!/usr/bin/env bash
set -euo pipefail

REPO_URL="https://github.com/romawka8191-tech/phil.git"
BRANCH="trader-brain-v1"
APP_DIR="/opt/qti"
DATA_DIR="/opt/qti/data"
ENV_FILE="/etc/qti.env"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run with: sudo bash deploy/oracle/bootstrap.sh"
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y git curl ca-certificates python3 python3-venv python3-pip openssl

if [[ ! -d "$APP_DIR/.git" ]]; then
  git clone --depth 1 --branch "$BRANCH" "$REPO_URL" "$APP_DIR"
else
  git -C "$APP_DIR" fetch origin "$BRANCH"
  git -C "$APP_DIR" checkout "$BRANCH"
  git -C "$APP_DIR" pull --ff-only origin "$BRANCH"
fi

mkdir -p "$DATA_DIR"
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install --upgrade pip
"$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt"

if [[ ! -f "$ENV_FILE" ]]; then
  TOKEN="$(openssl rand -hex 32)"
  cat > "$ENV_FILE" <<EOF
QTI_DASHBOARD_TOKEN=$TOKEN
QTI_HISTORY_DB=$DATA_DIR/qti_history.sqlite3
QTI_JOURNAL_PATH=$DATA_DIR/qti_events.jsonl
QTI_AUTO_DISCOVER=true
QTI_BYBIT_CATEGORY=spot
QTI_BYBIT_INTERVAL=5
QTI_MAX_SYMBOLS=0
QTI_FLOW_SYMBOLS=30
QTI_HISTORY_PREFILL=true
QTI_PREFILL_CONCURRENCY=5
QTI_PAPER_AUTOTRADE=true
QTI_PAPER_KILL_SWITCH=false
PYTHONUNBUFFERED=1
EOF
  chmod 600 "$ENV_FILE"
fi

cat > /etc/systemd/system/qti.service <<EOF
[Unit]
Description=Quantum Trading Intelligence paper-only engine
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=$APP_DIR
EnvironmentFile=$ENV_FILE
ExecStart=$APP_DIR/.venv/bin/uvicorn qti_engine.serve:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=10
TimeoutStopSec=30

[Install]
WantedBy=multi-user.target
EOF

# Optional HTTPS access without buying a domain: Cloudflare Quick Tunnel.
ARCH="$(dpkg --print-architecture)"
if [[ "$ARCH" == "arm64" ]]; then
  DEB_URL="https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64.deb"
elif [[ "$ARCH" == "amd64" ]]; then
  DEB_URL="https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb"
else
  echo "Unsupported CPU architecture for cloudflared: $ARCH"
  exit 1
fi
curl -fsSL "$DEB_URL" -o /tmp/cloudflared.deb
apt-get install -y /tmp/cloudflared.deb
rm -f /tmp/cloudflared.deb

cat > /etc/systemd/system/qti-tunnel.service <<'EOF'
[Unit]
Description=Temporary HTTPS access to QTI dashboard (Cloudflare Quick Tunnel)
After=network-online.target qti.service
Wants=network-online.target

[Service]
Type=simple
ExecStart=/usr/bin/cloudflared tunnel --no-autoupdate --url http://127.0.0.1:8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now qti.service qti-tunnel.service

echo
echo "QTI service status:"
systemctl --no-pager --full status qti.service || true
echo
echo "Dashboard token (keep private):"
grep '^QTI_DASHBOARD_TOKEN=' "$ENV_FILE" | cut -d= -f2
echo
echo "HTTPS dashboard URL will appear in:"
echo "sudo journalctl -u qti-tunnel -n 100 --no-pager"
echo
echo "Worker health (on the VM):"
echo "curl -s http://127.0.0.1:8000/api/worker-health"
echo
echo "REAL ORDERS ARE DISABLED. PAPER MODE ONLY."
