#!/usr/bin/env bash
set -euo pipefail

DOMAIN=modu.42.121.17.239.sslip.io
PORT=8700
CONF=/etc/nginx/sites-available/modu-reader

echo "===== 1. 写 nginx 站点（新文件，不动现有站点） ====="
cat > "$CONF" <<NGINX
server {
    listen 80;
    listen [::]:80;
    server_name $DOMAIN;

    client_max_body_size 40m;

    # 访问日志单独放，方便排查，不污染现有站点日志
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

        # AI 流式输出必须关缓冲
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;

        # 章节正文与封面走浏览器缓存
        add_header X-App "modu-reader" always;
    }
}
NGINX

ln -sfn "$CONF" /etc/nginx/sites-enabled/modu-reader

echo "===== 2. 语法检查（文档要求：改完先 nginx -t） ====="
nginx -t

echo "===== 3. reload ====="
systemctl reload nginx
sleep 1

echo "===== 4. 本地 Host 头验证 ====="
curl -s -o /dev/null -w "http=%{http_code}\n" -H "Host: $DOMAIN" "http://127.0.0.1/api/health"

echo "===== 5. 公网验证（走域名） ====="
curl -s -o /dev/null -w "public_http=%{http_code}\n" --max-time 15 "http://$DOMAIN/api/health" || echo "public http 未通（可能是 DNS 或安全组）"

echo "===== 6. 签发证书 ====="
if [ -d "/etc/letsencrypt/live/$DOMAIN" ]; then
  echo "证书已存在，跳过"
else
  certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos \
    -m admin@modu.local --redirect --keep-until-expiring 2>&1 | tail -12
fi

echo "===== 7. 最终验证 ====="
nginx -t
curl -s -o /dev/null -w "https_local=%{http_code}\n" -k "https://127.0.0.1/api/health" -H "Host: $DOMAIN" || true
curl -s -o /dev/null -w "public_https=%{http_code}\n" --max-time 15 "https://$DOMAIN/api/health" || echo "public https 未通"

echo "===== 8. 站点列表（确认没动别人的） ====="
ls /etc/nginx/sites-enabled/
