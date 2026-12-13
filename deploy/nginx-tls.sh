#!/usr/bin/env bash
set -euo pipefail

DOMAIN=modu.42.121.17.239.sslip.io
PORT=8700
WEBROOT=/var/www/modu-acme
CONF=/etc/nginx/sites-available/modu-reader

echo "===== 1. 备份现有配置 ====="
cp "$CONF" "$CONF.bak.$(date +%s)"

echo "===== 2. 重写站点（80 + 443 双栈） ====="
cat > "$CONF" <<NGINX
# modu-reader —— 小说阅读器
# 只监听 127.0.0.1:${PORT} 的后端，由这里反代出去
# 生成时间: $(date -Is)

# ---------- HTTP ----------
server {
    listen 80;
    listen [::]:80;
    server_name $DOMAIN;

    client_max_body_size 40m;

    access_log /var/log/nginx/modu-reader.access.log;
    error_log  /var/log/nginx/modu-reader.error.log;

    location /.well-known/acme-challenge/ {
        root $WEBROOT;
        default_type text/plain;
        try_files \$uri =404;
    }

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

# ---------- HTTPS ----------
# 目前用自签证书。拿到真证书后替换下面两行即可：
#   ssl_certificate     /etc/ssl/modu/fullchain.pem;
#   ssl_certificate_key /etc/ssl/modu/privkey.pem;
server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name $DOMAIN;

    client_max_body_size 40m;

    ssl_certificate     /etc/ssl/modu/mod.crt;
    ssl_certificate_key /etc/ssl/modu/mod.key;
    ssl_protocols       TLSv1.2 TLSv1.3;
    ssl_ciphers         HIGH:!aNULL:!MD5;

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

echo "===== 3. nginx -t ====="
nginx -t 2>&1 | tail -3

echo "===== 4. reload ====="
systemctl reload nginx
sleep 1

echo "===== 5. 验证 ====="
curl -s -o /dev/null -w "http  health = %{http_code}\n" -H "Host: $DOMAIN" http://127.0.0.1/api/health
curl -sk -o /dev/null -w "https health = %{http_code}\n" -H "Host: $DOMAIN" https://127.0.0.1/api/health
curl -s -o /dev/null -w "http  home   = %{http_code}\n" -H "Host: $DOMAIN" http://127.0.0.1/api/books/home

echo "===== 6. 站点列表（确认没动别人） ====="
ls /etc/nginx/sites-enabled/
