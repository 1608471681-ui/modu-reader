# 用 Token 直接推送（绕开凭证弹窗）
#
# 用法：
#   .\push-with-token.ps1 -Token "ghp_xxxxxxxx"
#
# 说明：
#   - Token 必须同时勾选 repo 和 workflow 两个权限
#   - 推送完成后会自动把 token 从 git 配置里移除
#   - token 只在本次命令中出现在内存里，不写入任何文件

param(
    [Parameter(Mandatory = $true)]
    [string]$Token,

    [string]$User = "1608471681-ui",
    [string]$Repo = "https://github.com/1608471681-ui/modu-reader.git",
    [string]$Branch = "main"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Ok($m)   { Write-Host $m -ForegroundColor Green }
function Warn($m) { Write-Host $m -ForegroundColor Yellow }
function Info($m) { Write-Host $m -ForegroundColor Cyan }

if ($Token -notmatch '^(ghp_|github_pat_)') {
    Warn "Token 格式看起来不对（应该以 ghp_ 或 github_pat_ 开头）"
    Warn "收到的是：$($Token.Substring(0, [Math]::Min(8, $Token.Length)))..."
    $go = Read-Host "仍然继续？(y/N)"
    if ($go -ne 'y') { exit 1 }
}

# 校验 token 权限（顺便确认网络和凭据有效）
Info "校验 token…"
try {
    $h = @{ Authorization = "token $Token"; "User-Agent" = "modu-push" }
    $r = Invoke-RestMethod -Uri "https://api.github.com/user" -Headers $h -TimeoutSec 20
    Ok "  认证成功：$($r.login)"

    $scopes = ""
    try {
        $resp = Invoke-WebRequest -Uri "https://api.github.com/user" -Headers $h -TimeoutSec 20
        $scopes = $resp.Headers['X-OAuth-Scopes']
    } catch { }
    Info "  token 权限：$scopes"

    if ($scopes -and $scopes -notmatch 'workflow') {
        Warn ""
        Warn "!! 这个 token 没有 workflow 权限，推送会被 GitHub 拒绝。"
        Warn "   去 https://github.com/settings/tokens 重新生成，勾 repo + workflow"
        Warn ""
        $go = Read-Host "仍然尝试推送？(y/N)"
        if ($go -ne 'y') { exit 1 }
    }
} catch {
    Warn "token 校验失败：$($_.Exception.Message)"
    Warn "可能是 token 过期或复制不全"
    exit 1
}

# 用内嵌 token 的 URL 推送
$authUrl = $Repo -replace '^https://', "https://${User}:${Token}@"

Info ""
Info "推送中…"
git remote set-url origin $authUrl
try {
    git push -u origin $Branch
    if ($LASTEXITCODE -ne 0) { throw "git push 返回 $LASTEXITCODE" }
} finally {
    # 无论成败，都把 token 从配置里抹掉
    git remote set-url origin $Repo
}

Ok ""
Ok "推送成功！"
Write-Host ""
Write-Host "════════════════════════════════════════════════"
Write-Host " 下一步：触发云编译"
Write-Host "════════════════════════════════════════════════"
Write-Host ""
Write-Host " 1. 打开  https://github.com/1608471681-ui/modu-reader/actions"
Write-Host " 2. 左侧点  build-ios-ipa"
Write-Host " 3. 右侧点  Run workflow  →  绿色 Run workflow"
Write-Host " 4. 等 10-15 分钟"
Write-Host " 5. 页面底部 Artifacts 下载 ModuReader-unsigned-ipa"
Write-Host ""
