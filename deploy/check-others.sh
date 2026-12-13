#!/usr/bin/env bash
echo "===== xiaojuzi ====="
systemctl status xiaojuzi --no-pager -n 15 2>&1 | head -25
echo
echo "===== fish-panel ====="
systemctl status fish-panel --no-pager -n 15 2>&1 | head -25
echo
echo "===== 所有 unit 里有没有这两个 ====="
systemctl list-unit-files | grep -Ei "xiaojuzi|fish|panel" || echo "no unit file"
echo
echo "===== 这两个站点的端口是否还在监听 ====="
ss -lntp | grep -E "8788|8700" || true
echo
echo "===== apt/dpkg 最近操作时间 ====="
ls -la --time-style=full-iso /var/log/apt/history.log
tail -25 /var/log/apt/history.log
echo
echo "===== 上次开机时间 ====="
uptime -s
