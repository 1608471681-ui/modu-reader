# 墨读 · 一键发布到 GitHub 触发 iOS 云编译
#
# 用法（两种）：
#   1) 已有仓库：  .\publish.ps1 -Repo "https://github.com/你的名字/modu-reader.git"
#   2) 交互输入：  .\publish.ps1
#
# 首次推送需要 GitHub 认证。推荐用 Personal Access Token：
#   GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic)
#   → Generate new token → 勾选 repo → 复制
# 推送时用户名填 GitHub 用户名，密码填这个 token。

param(
    [string]$Repo = "",
    [string]$Branch = "main"
)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
Set-Location $root

function Info($m) { Write-Host $m -ForegroundColor Cyan }
function Ok($m)   { Write-Host $m -ForegroundColor Green }
function Warn($m) { Write-Host $m -ForegroundColor Yellow }

# ── 1. 检查 git 仓库 ──
if (-not (Test-Path ".git")) {
    Info "初始化 git 仓库…"
    git init | Out-Null
    git config user.email "dev@modu.local"
    git config user.name "modu"
}

# ── 2. 检查有无未提交改动 ──
$dirty = git status --porcelain
if ($dirty) {
    Info "发现未提交改动，正在提交…"
    git add -A
    $msg = "update: $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
    git commit -m $msg | Out-Null
}

# ── 3. 分支名 ──
$cur = (git rev-parse --abbrev-ref HEAD).Trim()
if ($cur -ne $Branch) {
    git branch -M $Branch
    Ok "分支已切换到 $Branch"
}

# ── 4. 远程仓库 ──
$existing = git remote 2>$null
if (-not $Repo) {
    if ($existing -contains "origin") {
        $Repo = (git remote get-url origin).Trim()
        Info "使用已有远程：$Repo"
    } else {
        Write-Host ""
        Warn "还没有配置 GitHub 仓库。"
        Write-Host "请先在 GitHub 上新建一个空仓库（不要勾选 README/.gitignore），然后粘贴它的地址。"
        Write-Host "例如：https://github.com/yourname/modu-reader.git"
        Write-Host ""
        $Repo = Read-Host "仓库地址"
        if (-not $Repo) {
            Warn "没填仓库地址，已退出。"
            exit 1
        }
    }
}

# 地址格式校验，防止手滑
if ($Repo -notmatch '^https?://') {
    Write-Host ""
    Warn "仓库地址格式不对：$Repo"
    Write-Host "  应该长这样：https://github.com/你的名字/modu-reader.git"
    exit 1
}
if ($Repo -notmatch 'github\.com') {
    Warn "提醒：这个地址不是 github.com 的，Actions 可能跑不了。"
}

if ($existing -contains "origin") {
    git remote set-url origin $Repo
} else {
    git remote add origin $Repo
}
Ok "远程仓库：$Repo"

# ── 5. 推送 ──
Write-Host ""
Info "开始推送（如果弹认证窗口：用户名填 GitHub 用户名，密码填 Personal Access Token）…"
Write-Host ""

git push -u origin $Branch

if ($LASTEXITCODE -ne 0) {
    Warn "推送失败。常见原因："
    Write-Host "  · 认证失败 → 用 Personal Access Token 当密码"
    Write-Host "  · 仓库不存在 → 先去 GitHub 网页新建"
    Write-Host "  · 网络问题 → 稍后重试或开代理（只在终端生效）"
    exit 1
}

Ok "推送成功！"
Write-Host ""

# ── 6. 给出下一步 ──
$actionsUrl = $Repo -replace '\.git$', '' -replace '^https://github\.com/', 'https://github.com/'
$actionsUrl = "$actionsUrl/actions"

Write-Host "════════════════════════════════════════════════" -ForegroundColor DarkGray
Write-Host " 下一步：触发云编译" -ForegroundColor White
Write-Host "════════════════════════════════════════════════" -ForegroundColor DarkGray
Write-Host ""
Write-Host " 1. 打开  $actionsUrl"
Write-Host " 2. 左侧点  build-ios-ipa"
Write-Host " 3. 右侧点  Run workflow  →  Run workflow"
Write-Host " 4. 等 10-15 分钟（黄点转绿勾）"
Write-Host " 5. 进这次运行，页面底部 Artifacts 下载 ModuReader-unsigned-ipa"
Write-Host " 6. 解压得到 .ipa，用安河签签名安装"
Write-Host ""
Write-Host " 如果第一次就失败，把报错那一步的日志发我，我改 workflow。" -ForegroundColor Yellow
Write-Host ""
