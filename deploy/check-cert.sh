#!/usr/bin/env bash
for d in /etc/letsencrypt/live/*/; do
  name=$(basename "$d")
  [ "$name" = "README" ] && continue
  echo "=== $name ==="
  openssl x509 -in "$d/cert.pem" -noout -ext subjectAltName 2>/dev/null | tail -n +2 | tr -d ' '
  openssl x509 -in "$d/cert.pem" -noout -enddate
done
