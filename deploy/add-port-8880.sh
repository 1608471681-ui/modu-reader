#!/usr/bin/env bash
set -euo pipefail

DOMAIN=modu.42.121.17.239.sslip.io
PORT=8700
CONF=/etc/nginx/sites-available/modu-reader

echo "===== 1. 备份 ====="
cp "$CONF" "$CONF.bak.$(date +%s)"

echo "===== 2. 追加 8880 明文端口（绕开 80 的干扰） ====="
if grep -q "listen 8880" "$CONF"; then
  echo "8880 already configured"
else
  cat >> "$CONF" <<NGINX

# ---------- 8880：给 App / 手机直连用的明文端口 ----------
# 目的：80 端口在国内链路上经常被 RST，这里换一个非保留端口走同样的反代
server {
    listen 8880;
    listen [::]:8880;
    server_name $DOMAIN _;

    client_max_body_size 40m;

    access_log /var/log/nginx/modu-reader.access.log;
    error_log  /var/log/nginx/modu-reader.error.log;

    location / {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_http_version 1.1;
        proxy_set_header Host              \$host;
        proxy_set_header X-Real-IP         \$remote_addr;
        proxy_set_header X-Forwarded-For   \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header Upgrade           \$http_upgrade;
        proxy_set_header Connection        "upgrade";
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
        add_header X-App "modu-reader" always;
    }
}
NGINX
  echo "appended"
fi

echo "===== 3. 语法检查 ====="
nginx -t 2>&1 | tail -2

echo "===== 4. reload ====="
systemctl reload nginx
sleep 1

echo "===== 5. 验证 ====="
curl -s -o /dev/null -w "8880 health = %{http_code}\n" -H "Host: $DOMAIN" http://127.0.0.1:8880/api/health
curl -s -o /dev/null -w "8880 home   = %{http_code}\n" -H "Host: $DOMAIN" http://127.0.0.1:8880/
ss -lntp | grep -E ":8880|:80 |:443 " || true

echo "===== 6. 安全组提醒 ====="
echo "如果外部访问不通，去阿里云控制台 → 安全组 → 入方向 加 8880/TCP"
