#!/usr/bin/env bash
set -uo pipefail

DOMAIN=modu.42.121.17.239.sslip.io
WEBROOT=/var/www/modu-acme

echo "===== 1. 安装 acme.sh ====="
if [ ! -f /root/.acme.sh/acme.sh ]; then
  curl -s https://get.acme.sh | sh -s email=admin@modu.local >/dev/null 2>&1
fi
/root/.acme.sh/acme.sh --version 2>&1 | head -2

echo "===== 2. 切到 ZeroSSL ====="
/root/.acme.sh/acme.sh --set-default-ca --server zerossl 2>&1 | tail -2

echo "===== 3. 签发（webroot） ====="
/root/.acme.sh/acme.sh --issue -d "$DOMAIN" -w "$WEBROOT" --keylength ec-256 2>&1 | tail -20

echo "===== 4. 结果 ====="
ls -la /root/.acme.sh/"$DOMAIN"_ecc/ 2>/dev/null || echo "ZeroSSL 未成功"

echo "===== 5. 回退方案：自签 ECC 证书 ====="
if [ ! -f /root/.acme.sh/"$DOMAIN"_ecc/fullchain.cer ]; then
  mkdir -p /etc/ssl/modu
  openssl ecparam -genkey -name prime256v1 -out /etc/ssl/modu/mod.key 2>/dev/null
  openssl req -new -x509 -days 825 -key /etc/ssl/modu/mod.key \
    -out /etc/ssl/modu/mod.crt \
    -subj "/CN=$DOMAIN" \
    -addext "subjectAltName=DNS:$DOMAIN" 2>/dev/null
  echo "自签证书已生成："
  ls -la /etc/ssl/modu/
  openssl x509 -in /etc/ssl/modu/mod.crt -noout -subject -dates
fi
