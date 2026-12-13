# 装到 iPhone：三条路，选一条

你手机上的「安河签」是自签工具，能装未签名 IPA。所以下面三条都能走通，按你的条件挑：

| 路线 | 需要什么 | 耗时 | 体验 | 适合 |
|---|---|---|---|---|
| **A. PWA（推荐先用这个）** | 只需要 iPhone + Safari | 5 分钟 | 全屏、有图标、离线可读，**和 App 几乎无差别** | 先跑起来看效果 |
| **B. 自签 IPA** | GitHub 账号（免费）+ 安河签 + 证书 | 30–60 分钟 | 真 App 壳，能用到系统能力 | 要"和真软件一模一样" |
| C. 上架 App Store | 苹果开发者账号 ¥688/年 + 审核 | 数周 | 最好 | 要给别人用 |

**关键事实**：苹果 App 必须在 macOS 上用 Xcode 编译。你没有 Mac 也能做——用 GitHub Actions 的免费 macOS 机器云编译（路线 B）。本仓库的 `.github/workflows/build-ios-ipa.yml` 已经写好了。

---

## 路线 A：PWA —— 5 分钟装到桌面

### 1. 让手机能访问到服务器

手机和你电脑要在同一个 WiFi 下，先把后端跑起来（**用局域网 IP 监听**，不是 127.0.0.1）：

```powershell
# 电脑上
cd novel-reader\server
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

查电脑的局域网 IP：

```powershell
ipconfig | Select-String "IPv4"
# 例如 192.168.1.10
```

Windows 防火墙要放行 8000：

```powershell
New-NetFirewallRule -DisplayName "modu-reader" -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow
```

### 2. Safari 打开，添加到主屏幕

1. iPhone 用 **Safari**（不是微信、不是 Chrome）打开 `http://192.168.1.10:8000/`
2. 点底部 **分享** 按钮 → **添加到主屏幕**
3. 名字改成「墨读」→ 添加
4. 从桌面图标打开 → 全屏无地址栏，就是 App 的样子

### 3. 如果打开空白

点右上角 ⚙ → 填服务器地址 `http://192.168.1.10:8000` → 保存并重连。

> iOS 16.4+ 的 PWA 支持 Web Push；阅读器这种场景用不到推送，所以 PWA 完全够。

---

## 路线 B：自签 IPA（真 App）

### 整体流程

```
GitHub 仓库 ──push──> GitHub Actions (macos-14) ──编译──> 未签名 IPA
                                                              │
                                                              ▼
                                          下载 IPA → 安河签导签 → 安装到 iPhone
```

### 1. 推代码到 GitHub

```powershell
cd novel-reader
git init
git add .
git commit -m "墨读 v1"
git branch -M main
git remote add origin https://github.com/<你的用户名>/modu-reader.git
git push -u origin main
```

### 2. 触发编译

GitHub 仓库 → **Actions** → 左侧 `build-ios-ipa` → **Run workflow** → 等 8–15 分钟。

产物在 run 页面的 **Artifacts** 里：`ModuReader-unsigned-ipa`，下载解压得到 `ModuReader-unsigned.ipa`。

### 3. 用安河签签名

1. 把 IPA 传到手机（AirDrop / 微信文件传输 / iCloud 都行）
2. 安河签 → **应用源** / **文件夹** → 找到 IPA
3. 点它 → **签名**
4. 选证书（你截图里那张 `Darnell Collins`，有效期到 2027-03）
5. 等签名完成 → **安装**

签名完成后应用会出现在桌面，图标就是 `墨读`。

### 4. 首次打开

- 设置 → 通用 → VPN与设备管理 → 信任对应证书
- 打开 App → 右上角 ⚙ → 填服务器地址 → 保存

App 里的 WebView 走 `capacitor://localhost`，所以**必须**填一个手机能访问到的后端地址。

---

## 证书与掉签（必须知道）

| 证书类型 | 有效期 | 说明 |
|---|---|---|
| 免费 Apple ID 自签 | **7 天** | 每周重签一次，能用但烦 |
| 个人开发者证书 | 1 年 | ¥688/年，设备数上限 100 |
| **企业证书（你截图里的）** | 1 年 | 卖家提供的共享证书，**随时可能被苹果吊销** |
| 付费签名服务 | 按月/年 | 掉签包补，最省心 |

掉签的表现：点图标闪退 / 提示"无法验证 App"。
处理：重新签名安装即可，**书架和进度在服务器上，重装不丢**（这是有后端的好处）。

想彻底不掉签：走 App Store 上架，或者自己有开发者账号 + 自己的设备 UDID 做 Ad-Hoc 签名。

---

## 自签能做到什么、做不到什么

| 能力 | 自签 IPA | PWA | 上架 App Store |
|---|---|---|---|
| 全屏 + 桌面图标 | ✅ | ✅ | ✅ |
| 离线缓存 | ✅ | ✅ | ✅ |
| 后台下载整本 | ✅ | ❌ | ✅ |
| 系统 TTS 听书 | ✅（原生插件） | ⚠️ 只能用 Web Speech | ✅ |
| 推送通知 | ⚠️ 需证书配置 | ✅ 16.4+ | ✅ |
| 调用相册/文件 | ✅ | ⚠️ 部分 | ✅ |
| 分享到微信 | ✅ | ⚠️ 只能复制链接 | ✅ |
| 换手机不重装 | ❌ | ✅ | ✅ |

**结论**：阅读器 90% 的体验 PWA 就能做到。真需要"一模一样"的，是**翻页手感**和**听书**——这两个 PWA 都能做（翻页已经在 `reader.js` 里用 Canvas 实现了仿真卷曲）。

---

## 服务器放哪

| 场景 | 做法 |
|---|---|
| 自己一个人用 | 电脑跑，手机连局域网（同 WiFi） |
| 出门也要用 | 电脑开内网穿透（frp / cloudflared / tailscale），或买台云服务器 |
| 给朋友用 | 云服务器 + 域名 + HTTPS（PWA 的 Service Worker 要求 HTTPS，localhost 除外） |

> PWA 的离线缓存和"添加到主屏幕"在 **HTTPS** 下才完整生效。局域网 http 也能用，但部分能力受限。

---

## 常见问题

**Q：编译失败 `pod install` 报错？**
Actions 里换 `macos-13` runner，或者删掉 `Podfile.lock` 重跑。

**Q：IPA 装上去闪退？**
证书没签对，或者 App 的 Bundle ID 和证书不匹配。安河签里改 Bundle ID（比如 `com.modu.reader.123`）再签。

**Q：App 里一直转圈连不上？**
服务器地址填错，或者后端只监听了 `127.0.0.1`。检查：
```powershell
# 电脑上执行，看是不是 0.0.0.0
netstat -ano | Select-String ":8000"
```

**Q：翻页卡？**
`reader.js` 里 `settings.turn` 切到 `slide`（覆盖翻页）性能最好；`curl` 在 A12 以上的机器 60fps 没问题。

**Q：能不能直接抓 QQ阅读/番茄的书？**
技术上能，商用不能。正经做：公版书（明清小说、民国公版）先铺量，再签作者。
