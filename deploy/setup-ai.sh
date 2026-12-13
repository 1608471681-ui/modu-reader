#!/usr/bin/env bash
set -euo pipefail

APP=/opt/modu-reader
ENV_FILE=/etc/modu-reader.env
KEY="__OPENAI_KEY__"

echo "===== 1. 写环境文件（600，只有 root 可读） ====="
TOKEN=$(head -c 24 /dev/urandom | base64 | tr -d '/+=' | head -c 32)
cat > "$ENV_FILE" <<ENV
# 墨读 —— 服务端环境变量（含密钥，权限 600）
GATEWAY_TOKEN=$TOKEN

# ---- AI 上游（DeepSeek） ----
AI_PROVIDERS=openai
OPENAI_BASE=https://api.deepseek.com/v1
OPENAI_KEY=$KEY
OPENAI_MODEL=deepseek-chat
AI_TIMEOUT=180
AI_LOG_DIR=/var/log/modu-ai

# ---- 后端服务 ----
JWT_SECRET=$(head -c 32 /dev/urandom | base64 | tr -d '/+=' | head -c 40)
AI_GATEWAY_URL=http://127.0.0.1:8701
ENV
chmod 600 "$ENV_FILE"
chown root:root "$ENV_FILE"
echo "written: $ENV_FILE"

mkdir -p /var/log/modu-ai

echo "===== 2. 更新后端 service（改用 EnvironmentFile） ====="
cat > /etc/systemd/system/modu-reader.service <<UNIT
[Unit]
Description=Modu Reader API (novel reader backend)
After=network.target modu-ai.service
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=$APP/server
EnvironmentFile=$ENV_FILE
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONIOENCODING=utf-8
ExecStart=$APP/venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8700 --workers 2 --proxy-headers --forwarded-allow-ips=127.0.0.1
Restart=always
RestartSec=3
StandardOutput=append:/var/log/modu-reader.log
StandardError=append:/var/log/modu-reader.log

[Install]
WantedBy=multi-user.target
UNIT

echo "===== 3. 创建 AI 网关 service ====="
cat > /etc/systemd/system/modu-ai.service <<UNIT
[Unit]
Description=Modu AI Gateway (OpenAI-compatible, persona prompts)
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=$APP/ai-gateway
EnvironmentFile=$ENV_FILE
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONIOENCODING=utf-8
ExecStart=$APP/venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8701
Restart=always
RestartSec=3
StandardOutput=append:/var/log/modu-ai.log
StandardError=append:/var/log/modu-ai.log

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable modu-ai >/dev/null 2>&1
systemctl restart modu-ai
sleep 4
systemctl restart modu-reader
sleep 3

echo "===== 4. 状态 ====="
systemctl is-active modu-ai modu-reader | tr '\n' ' '; echo
ss -lntp | grep -E "8700|8701" || true

echo "===== 5. 网关直连测试 ====="
curl -s --max-time 10 http://127.0.0.1:8701/health; echo
curl -s --max-time 10 http://127.0.0.1:8701/v1/personas; echo

echo "===== 6. 后端 → 网关 全链路测试 ====="
cd $APP/server
TOKEN_VAL=$(grep '^GATEWAY_TOKEN=' $ENV_FILE | cut -d= -f2)
../venv/bin/python - <<'PY'
import httpx, json, os
tok = None
with open('/etc/modu-reader.env') as f:
    for line in f:
        if line.startswith('GATEWAY_TOKEN='):
            tok = line.strip().split('=', 1)[1]
base = 'http://127.0.0.1:8700'
c = httpx.Client(base_url=base, timeout=180)
r = c.post('/api/auth/login', json={'email': 'demo@demo.com', 'password': 'demo1234'})
print('login:', r.status_code)
H = {'Authorization': 'Bearer ' + r.json()['token']}
r = c.post('/api/ai/ask', headers=H, json={
    'book_id': 10, 'chapter_idx': 1, 'persona': 'critic',
    'question': '这一章的悬念设计得怎么样？三句话说完。',
    'stream': False,
}, timeout=180)
print('ask  :', r.status_code)
if r.status_code == 200:
    print(r.json()['choices'][0]['message']['content'][:300])
else:
    print(r.text[:300])
PY

echo "===== 7. 日志 ====="
tail -5 /var/log/modu-ai.log 2>/dev/null || echo "(no ai log yet)"
