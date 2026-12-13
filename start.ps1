# 墨读 · 一键启动
# 用法: .\start.ps1            （后端 + AI 网关）
#       .\start.ps1 -BackendOnly
param(
    [switch]$BackendOnly,
    [int]$Port = 8000,
    [int]$AiPort = 8001
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'

if (-not (Test-Path $py)) {
    Write-Host "首次运行，创建虚拟环境..." -ForegroundColor Cyan
    python -m venv (Join-Path $root '.venv')
    & $py -m pip install -q -r (Join-Path $root 'server\requirements.txt')
    & $py -m pip install -q -r (Join-Path $root 'ai-gateway\requirements.txt')
}

# 初始化数据
if (-not (Test-Path (Join-Path $root 'server\novel.db'))) {
    Write-Host "初始化演示数据..." -ForegroundColor Cyan
    Push-Location (Join-Path $root 'server')
    & $py seed.py
    Pop-Location
}

# 局域网 IP
$ips = (Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -notmatch '^(127\.|169\.254\.)' -and $_.PrefixOrigin -ne 'WellKnown' } |
    Select-Object -ExpandProperty IPAddress) -join ', '

Write-Host ""
Write-Host "  墨读 已启动" -ForegroundColor Green
Write-Host "  ─────────────────────────────" -ForegroundColor DarkGray
Write-Host "  本机访问 : http://127.0.0.1:$Port/"
Write-Host "  手机访问 : http://<局域网IP>:$Port/    ($ips)"
Write-Host "  API 文档 : http://127.0.0.1:$Port/docs"
if (-not $BackendOnly) {
    Write-Host "  AI 网关  : http://127.0.0.1:$AiPort/v1"
}
Write-Host "  ─────────────────────────────" -ForegroundColor DarkGray
Write-Host "  演示账号 : demo@demo.com / demo1234"
Write-Host ""

Push-Location (Join-Path $root 'server')
try {
    & $py -m uvicorn app.main:app --host 0.0.0.0 --port $Port
} finally {
    Pop-Location
}
