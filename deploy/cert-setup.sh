#!/usr/bin/env bash
set -euo pipefail

DOMAIN=modu.42.121.17.239.sslip.io
WEBROOT=/var/www/modu-acme
CONF=/etc/nginx/sites-available/modu-reader

echo "===== 1. 准备 webroot ====="
mkdir -p "$WEBROOT/.well-known/acme-challenge"
echo "acme-ok-$(date +%s)" > "$WEBROOT/.well-known/acme-challenge/selftest"
chown -R www-data:www-data "$WEBROOT" 2>/dev/null || true
chmod -R 755 "$WEBROOT"

echo "===== 2. 在现有 server 块里加 acme location（放在 proxy 之前） ====="
python3 - "$CONF" "$WEBROOT" <<'PY'
import sys, re, pathlib
conf, webroot = sys.argv[1], sys.argv[2]
p = pathlib.Path(conf)
s = p.read_text()
block = f"""    # ACME 校验走静态目录，不代理到后端
    location /.well-known/acme-challenge/ {{
        root {webroot};
        default_type text/plain;
        try_files $uri =404;
    }}

"""
if "acme-challenge" not in s:
    s = s.replace("    location / {", block + "    location / {", 1)
    p.write_text(s)
    print("inserted acme location")
else:
    print("acme location already present")
PY

echo "===== 3. nginx -t && reload ====="
nginx -t 2>&1 | tail -3
systemctl reload nginx
sleep 1

echo "===== 4. 本机自测 ====="
curl -s --max-time 10 -H "Host: $DOMAIN" "http://127.0.0.1/.well-known/acme-challenge/selftest" && echo

echo "===== 5. 公网自测（关键） ====="
curl -s --max-time 20 "http://$DOMAIN/.well-known/acme-challenge/selftest" && echo " <- 公网可达" || echo " <- 公网不可达"

echo "===== 6. 申请证书（webroot 模式，只签发不改配置） ====="
certbot certonly --webroot -w "$WEBROOT" -d "$DOMAIN" \
  --non-interactive --agree-tos -m admin@modu.local \
  --keep-until-expiring 2>&1 | tail -15

echo "===== 7. 证书结果 ====="
ls -la "/etc/letsencrypt/live/$DOMAIN/" 2>/dev/null || echo "无证书"
