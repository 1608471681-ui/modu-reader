#!/usr/bin/env bash
set -euo pipefail

APP_DIR=/opt/modu-reader
PORT=8700

echo "===== 1. venv ====="
cd "$APP_DIR"
[ -x venv/bin/python ] || python3 -m venv venv
./venv/bin/pip install -q --upgrade pip -i https://mirrors.aliyun.com/pypi/simple/ 2>&1 | tail -2 || true
./venv/bin/pip install -q -r server/requirements.txt -i https://mirrors.aliyun.com/pypi/simple/simple/ 2>/dev/null || \
./venv/bin/pip install -q -r server/requirements.txt -i https://mirrors.aliyun.com/pypi/simple/ 2>&1 | tail -3
./venv/bin/pip install -q -r ai-gateway/requirements.txt -i https://mirrors.aliyun.com/pypi/simple/ 2>&1 | tail -3

echo "===== 2. import check ====="
./venv/bin/python - <<'PY'
import fastapi, sqlalchemy, jwt, httpx, uvicorn
print("deps ok", fastapi.__version__, sqlalchemy.__version__)
PY

echo "===== 3. seed ====="
cd "$APP_DIR/server"
if [ ! -f novel.db ]; then
  ../venv/bin/python seed.py
else
  echo "db exists, skip seed"
fi

echo "===== 4. systemd unit ====="
JWT=$(head -c 32 /dev/urandom | base64 | tr -d '/+=' | head -c 40)
cat > /etc/systemd/system/modu-reader.service <<UNIT
[Unit]
Description=Modu Reader API (novel reader backend)
After=network.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=$APP_DIR/server
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONIOENCODING=utf-8
Environment=JWT_SECRET=$JWT
Environment=AI_GATEWAY_URL=http://127.0.0.1:8701
ExecStart=$APP_DIR/venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port $PORT --workers 2 --proxy-headers --forwarded-allow-ips=127.0.0.1
Restart=always
RestartSec=3
StandardOutput=append:/var/log/modu-reader.log
StandardError=append:/var/log/modu-reader.log

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable modu-reader >/dev/null 2>&1
systemctl restart modu-reader
sleep 3
systemctl is-active modu-reader
ss -lntp | grep ":$PORT" || true

echo "===== 5. smoke ====="
curl -s -o /dev/null -w "health=%{http_code}\n" "http://127.0.0.1:$PORT/api/health" || true
curl -s "http://127.0.0.1:$PORT/api/books/home" | head -c 200; echo

echo "===== 6. disk ====="
df -h / | tail -1
du -sh "$APP_DIR"
