# 桌面后台 + iOS 真 App

## 一、桌面后台（已完成）

桌面上现在有：

```
桌面/
├── 墨读后台.lnk          ← 双击这个
└── 墨读后台/
    ├── ModuAdmin.exe     ← 39 KB 主程序
    ├── app.ico
    ├── config.txt        ← 改服务器地址
    └── data/             ← 登录状态、窗口尺寸（自动生成）
```

**双击「墨读后台」就开一个独立窗口**，无地址栏、无标签页，跟原生软件一样。

### 实现方式

不是 Electron（那要装 150 MB 运行时），而是：

```
C# 启动器（39 KB）
  → 调用系统自带的 Edge，用 --app 模式打开
  → 独立 user-data-dir，登录状态会记住
  → --ignore-certificate-errors 解决自签证书
```

好处：**零依赖、秒开、不占内存**。Windows 10/11 都自带 Edge。

### 换服务器地址

打开 `桌面\墨读后台\config.txt`，改第一行：

```
https://你的新地址/admin/
```

保存后重新打开就生效。

### 登录

```
账号：admin
密码：<后台密码，见服务器 /var/log/modu-reader.log 或 /etc/modu-reader.env>
```

第一次登录后 token 存在 `data/profile` 里，下次直接进。

> 想换电脑用：把整个 `墨读后台` 文件夹拷过去就行，config.txt 一起带走。

---

## 二、iOS 真 App

### 为什么必须云编译

苹果规定：**iOS 应用只能用 macOS + Xcode 编译**。没有 Mac 就没有别的路。
GitHub 提供免费的 macOS 机器（每月 2000 分钟，一次构建约 15 分钟），这是唯一不需要买 Mac 的方案。

### 已经准备好的东西

| 文件 | 作用 |
|---|---|
| `mobile/` | Capacitor 壳工程 |
| `mobile/scripts/prepare.mjs` | 把阅读器打包进 App，注入服务器地址 |
| `mobile/resources/AppIcon.appiconset/` | 16 个尺寸的 iOS 图标 |
| `.github/workflows/build-ios-ipa.yml` | 云编译流水线 |
| `publish.ps1` | 一键推送代码到 GitHub |

### 你要做的（三步）

#### 第 1 步：注册 GitHub（如果还没有）

github.com → Sign up，免费。

#### 第 2 步：建一个空仓库

GitHub → 右上角 **+** → **New repository**
- Repository name：`modu-reader`
- Private（推荐，代码不公开）
- **不要**勾选 Add a README / .gitignore / license（必须是空仓库）
- Create

建完页面会显示仓库地址，复制下来。

#### 第 3 步：跑推送脚本

在项目目录下打开 PowerShell：

```powershell
cd C:\Users\nan\Documents\deepseek-harness\default-workspace\novel-reader
.\publish.ps1
```

它会问你仓库地址，粘贴进去。

**认证**：弹出登录窗口时，用户名填 GitHub 用户名，密码填 **Personal Access Token**（不是登录密码）：

> GitHub → 右上头像 → Settings → 最下面 Developer settings
> → Personal access tokens → Tokens (classic) → Generate new token (classic)
> → 勾选 `repo` → Generate → 复制那一串 `ghp_xxxx`

推送成功后，脚本会打印 Actions 页面地址。

#### 第 4 步：触发构建

1. 打开 `https://github.com/你的名字/modu-reader/actions`
2. 左边选 **build-ios-ipa**
3. 右边 **Run workflow** → 绿色按钮
4. 等 10–15 分钟（黄点变绿勾）
5. 点进这次运行，页面底部 **Artifacts** → 下载 `ModuReader-unsigned-ipa`
6. 解压得到 `ModuReader-unsigned.ipa`

#### 第 5 步：签名安装

1. IPA 传到手机（AirDrop / 微信文件传输）
2. 打开 **安河签** → 文件夹 → 找到 IPA
3. 点它 → 签名 → 选证书（你那张 `Darnell Collins`）
4. 装完桌面出现「**墨**」图标

首次打开如果提示"未受信任的企业级开发者"：
设置 → 通用 → VPN与设备管理 → 信任证书。

### App 里连服务器

App 内置了自动探测，会依次尝试：

```
https://modu.42.121.17.239.sslip.io
http://modu.42.121.17.239.sslip.io:8880
http://modu.42.121.17.239.sslip.io
```

哪个通用哪个。如果全都连不上，右上角 ⚙ → 手动填地址。

### 构建失败了怎么办

把失败那一步的日志复制给我，我改 workflow。
常见问题：
- `pod install` 超时 → 重跑一次
- `xcodebuild` 报错 → 看是不是 scheme 名字不对
- 图标报错 → 检查 AppIcon.appiconset 的 Contents.json

---

## 三、两个端的定位

| | 后台（Windows） | 阅读器（iOS） |
|---|---|---|
| 形态 | 桌面 exe，双击开窗口 | IPA，装到 iPhone |
| 给谁用 | 你自己（管卡密、看数据） | 用户（看书） |
| 内容 | 管理界面 | 书城 + 阅读器 + AI |
| 更新方式 | 改 config.txt 或替换 exe | 重新跑 Actions 出 IPA |

Web 版仍然保留（`https://modu.42.121.17.239.sslip.io`），方便你在电脑上快速看效果。

---

## 四、下一步能做什么

- 把 `.sslip.io` 换成自己的域名（要备案）
- 申请阿里云免费 SSL 证书，去掉自签警告
- 加听书（TTS）
- 加段评 / 本章说
- 加支付（卖卡密可以直接走微信/支付宝个人收款，发货用后台导出 CSV）
