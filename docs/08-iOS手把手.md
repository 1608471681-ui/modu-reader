# iOS 真 App · 手把手

从零到手机上出现「墨」图标。全程不需要 Mac。

预计耗时：**第一次 40–60 分钟**（大部分花在注册和等编译）。

---

## 目录

1. [注册 GitHub](#1-注册-github)
2. [建一个空仓库](#2-建一个空仓库)
3. [生成访问令牌（最容易卡住的一步）](#3-生成访问令牌)
4. [推送代码](#4-推送代码)
5. [触发云编译](#5-触发云编译)
6. [下载 IPA](#6-下载-ipa)
7. [传到手机并签名](#7-传到手机并签名)
8. [安装与信任](#8-安装与信任)
9. [首次打开配置](#9-首次打开配置)
10. [出错了怎么办](#10-出错了怎么办)

---

## 1. 注册 GitHub

打开 **https://github.com** → 右上角 **Sign up**

要填：
| 字段 | 填什么 |
|---|---|
| Email | 你的邮箱 |
| Password | 至少 15 位，或 8 位含数字和小写字母 |
| Username | 英文+数字，比如 `zhangsan2026` |
| 验证码 | 按提示拼图 |

**★ 关键：去邮箱点验证链接**

不验证邮箱，后面 Actions 跑不起来。注册完马上查邮箱，点邮件里那个 `Verify email address`。

**如果你在国内、GitHub 打不开**：
- 换手机热点试试
- 或者用 `https://github.com` 的镜像（不推荐，Actions 可能跑不了）
- 实在不行告诉我，换 Codemagic 方案

---

## 2. 建一个空仓库

登录后，右上角 **+** → **New repository**

按下表填：

| 字段 | 填什么 |
|---|---|
| Repository name | `modu-reader` |
| Description | 随便，可空 |
| **Public / Private** | 选 **Private**（代码不公开） |
| Add a README file | **不要勾** |
| Add .gitignore | **不要勾** |
| Choose a license | **不要勾** |

点绿色 **Create repository**。

**★ 这一步最重要的：三个初始化选项一个都不能勾。**
勾了就会和本地代码冲突，推送会失败。

创建完，页面会显示一个地址，长这样：

```
https://github.com/你的用户名/modu-reader.git
```

**复制这个地址**，下一步要用。

---

## 3. 生成访问令牌

GitHub 从 2021 年起不接受账号密码推送，必须用 Token。

### 3.1 进入 Token 页面

点右上角头像 → **Settings**（设置）

（注意是**你自己的** Settings，不是仓库的）

左侧菜单拉到**最下面** → **Developer settings**

→ **Personal access tokens** → **Tokens (classic)**

→ 右上角 **Generate new token** → **Generate new token (classic)**

### 3.2 填写

| 字段 | 填什么 |
|---|---|
| Note | `modu-reader` |
| Expiration | 选 **90 days** 或 No expiration |
| Select scopes | **只勾第一个 `repo`**（整个大项都勾上） |

拉到最下面，点绿色 **Generate token**。

### 3.3 ★ 立刻复制

页面会显示一串：

```
ghp_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

**只显示这一次，刷新就看不到了。** 马上复制，粘到记事本存着。

> 忘了复制怎么办？回到 Token 列表，删掉重新生成一个。

---

## 4. 推送代码

### 4.1 打开 PowerShell

按 `Win + R`，输入 `powershell`，回车。

### 4.2 进入项目目录

```powershell
cd C:\Users\nan\Documents\deepseek-harness\default-workspace\novel-reader
```

### 4.3 运行推送脚本

```powershell
.\publish.ps1
```

如果提示 `无法加载文件，因为在此系统上禁止运行脚本`，先执行一次：

```powershell
Set-ExecutionPolicy -Scope Process -Bypass
```

然后再运行 `.\publish.ps1`。

### 4.4 按提示操作

**第一步**，它会问：

```
仓库地址:
```

粘贴第 2 步复制的地址（`https://github.com/你的名字/modu-reader.git`），回车。

**第二步**，会弹出一个窗口：

```
Sign in to GitHub
Username:
Password:
```

- **Username**：你的 GitHub 用户名
- **Password**：**粘贴第 3 步的 token**（`ghp_xxxx`），不是你的登录密码

> 如果没弹窗，而是在 PowerShell 里直接问 `Username for 'https://github.com':`，一样填：用户名、token。

**第三步**，等它跑完。看到：

```
推送成功！
════════════════════════════
 下一步：触发云编译
```

就好了，记下它打印的 Actions 地址。

---

## 5. 触发云编译

浏览器打开：

```
https://github.com/你的用户名/modu-reader/actions
```

第一次进来会看到提示「Workflows aren't being run on this repository」，不用管。

### 5.1 选 workflow

左侧列表点 **build-ios-ipa**

### 5.2 运行

右侧会出现一行：

```
This workflow has a workflow_dispatch event trigger.   [Run workflow ▾]
```

点 **Run workflow** → 弹出小框 → 再点绿色 **Run workflow**

刷新页面，几秒后出现一条新记录，黄色圆点 + `build-ios-ipa`。

### 5.3 看进度

点进去，左侧能看到 15 个步骤依次变绿：

```
✓ Checkout
✓ Setup Node
✓ Show toolchain
✓ Install deps
✓ Build web assets
✓ Add iOS platform
✓ Inject app icon
✓ Patch Info.plist
✓ Pod install        ← 这步最慢，3-5 分钟
✓ Show scheme
✓ Build unsigned archive   ← 第二慢，5-8 分钟
✓ Verify archive
✓ Package unsigned IPA
✓ Upload IPA
```

**总耗时 10–15 分钟。**

期间可以干别的，但别关电脑（不影响，只是你不在就看不着）。

---

## 6. 下载 IPA

全部变绿之后：

1. 在**这次运行**的页面（不是列表页）
2. 拉到**最下面**
3. 看到 **Artifacts** 区域
4. 点 **ModuReader-unsigned-ipa** —— 会下载一个 `.zip`

5. 解压，得到 `ModuReader-unsigned.ipa`

> Artifacts 保留 30 天，过期了重新跑一次 workflow 就行。

---

## 7. 传到手机并签名

### 7.1 传到 iPhone

任选一种：
- **AirDrop**（Mac 传最简单）
- **微信**：发给「文件传输助手」→ 手机上点开 → 用其他应用打开 → 存储到「文件」
- **iCloud Drive**：电脑上传 → 手机「文件」App 里下载
- **QQ / 钉钉** 同理

**要点：IPA 必须存到 iPhone 的「文件」App 里**，安河签才能找到。

### 7.2 安河签签名

打开**安河签**：

1. 底部点 **文件夹**（你截图里第 4 个图标）
2. 找到 IPA 所在的目录（一般在下 **Download** 或 **IPA** 文件夹）
3. 点 `ModuReader-unsigned.ipa`
4. 弹出菜单选 **签名**
5. 证书选你那张 **Darnell Collins**（有效期到 2027-03）
6. 如果需要，改一下 Bundle ID，比如 `com.modu.reader.001`
   （**同一个证书装了多个 App 时，Bundle ID 必须不同**）
7. 点 **开始签名**
8. 完成后点 **安装**

装完桌面出现 **「墨」** 图标。

---

## 8. 安装与信任

第一次点开可能提示：

```
无法验证 App
需要开发者证书才能运行此 App
```

处理：

**设置 → 通用 → VPN与设备管理 → 企业级 APP → 找到 Darnell Collins → 信任**

然后回到桌面再点一次「墨」。

如果还是闪退：
- 证书掉了 → 重新签一次
- Bundle ID 冲突 → 签名时改个新的

---

## 9. 首次打开配置

App 会**自动探测服务器**，正常情况下打开就是书城。

如果显示「连不上服务器」：

1. 点 **设置服务器地址**
2. 填 **`https://modu.42.121.17.239.sslip.io`**
3. 保存并重连

### 成人区

右上角 **⚙** → 输入卡密 → 解锁。

卡密在后台生成：`https://modu.42.121.17.239.sslip.io/admin/`（`admin` / `<后台密码，见服务器 /var/log/modu-reader.log 或 /etc/modu-reader.env>`）

---

## 10. 出错了怎么办

### 推送失败

| 报错 | 原因 | 解决 |
|---|---|---|
| `Authentication failed` | 用登录密码而不是 token | 重新生成 token，用 `ghp_xxx` |
| `Repository not found` | 地址写错，或仓库不存在 | 检查地址，确认第 2 步仓库真的建了 |
| `rejected ... fetch first` | 建仓库时勾了 README | 删掉仓库重建（**不要勾任何初始化文件**） |
| `Unable to access ... 443` | 网络问题 | 换网络，或告诉我 |

### 编译失败

点进失败的运行，展开**红色叉**那一步，复制日志发我。

常见：

| 步骤 | 可能原因 |
|---|---|
| `Add iOS platform` | `npx cap add ios` 失败，一般是 npm 依赖问题 |
| `Pod install` | CocoaPods 源超时，重跑一次通常就好 |
| `Build unsigned archive` | Xcode 版本或 scheme 问题 |

### 装上去闪退

- 证书过期 / 被吊销
- Bundle ID 和证书不匹配
- 没信任证书（第 8 步）

### App 里白屏

服务器地址不对。右上角 ⚙ 手动填 `https://modu.42.121.17.239.sslip.io`。

---

## 附：更新 App 的流程

以后改了阅读器代码，重新出包只要两步：

```powershell
cd C:\Users\nan\Documents\deepseek-harness\default-workspace\novel-reader
.\publish.ps1
```

然后去 Actions 点 Run workflow，重复第 5–8 步。

---

## 附：如果你不想搞 GitHub

还有两条路：

**A. PWA（5 分钟，不算真 App）**
Safari 打开 `https://modu.42.121.17.239.sslip.io` → 分享 → 添加到主屏幕。
全屏、有图标、能离线，但没有 App Store 那种"安装"的感觉。

**B. 借一台 Mac**
在 Mac 上装 Xcode，我可以给你对应的本地编译命令，思路一样但没有 15 分钟等待。

---

**做完告诉我卡在哪一步，我把那一步拆得更细。**
