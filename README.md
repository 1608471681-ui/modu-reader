# 墨读 · 对标 QQ阅读 / 番茄的小说 App

**线上地址：http://modu.42.121.17.239.sslip.io**（已部署到阿里云 42.121.17.239）

手机浏览器打开 → 分享 → 添加到主屏幕，就是一个全屏 App。
要真 IPA，见 `docs/04-iOS安装与自签.md`。

---

## 现在能做什么

- **书城**：榜单、分类、搜索、封面墙
- **阅读器**：Canvas 排字分页（中文避头尾）、**仿真卷曲翻页**（可拖动跟手）、覆盖/淡入三种效果、字号/行距/字体/5 套背景、夜间模式
- **云端同步**：阅读进度按「章节 + 字内偏移」记录，换设备、换字号都不丢
- **内容**：TXT 自动分章导入、AI 批量生成整本
- **AI 共读**：5 个人格（续写/角色扮演/剧情解读/改写/成人向），流式输出，自带书籍上下文
- **PWA**：离线缓存、桌面图标、全屏

---

## 目录

```
novel-reader/
├── server/                 FastAPI 后端（用户/书库/书架/进度/书签/导入/AI 代理）
│   ├── app/
│   │   ├── main.py         入口，挂静态资源 + Service Worker
│   │   ├── models.py       SQLAlchemy 表结构
│   │   ├── txt_import.py   TXT 自动分章（正则 + 兜底硬切）
│   │   └── routers/        auth / books / user_data / ai / importer
│   └── seed.py             演示数据
├── reader-web/             阅读器前端（原生 JS，无构建）
│   ├── reader.js           ★ 分页算法 + 卷曲翻页 + 手势 + 进度
│   ├── style.css
│   ├── sw.js               Service Worker
│   └── manifest.webmanifest
├── ai-gateway/             破甲 AI 网关（OpenAI 兼容，多 provider 故障转移）
│   ├── app/prompts.py      ★ 五层人格提示词
│   ├── app/guard.py        输入净化（防提示注入）
│   └── mock_ollama.py      没显卡时验证流式链路用
├── mobile/                 Capacitor iOS 壳（配合 GitHub Actions 出 IPA）
├── tools/
│   ├── novel_factory.py    AI 批量生成整本书 → 可选直接推服务器
│   ├── push_book.py        txt / 目录 → 服务器
│   └── make_icons.py       生成 App 图标
├── deploy/                 阿里云部署脚本（install / nginx / cert）
├── docs/                   方案文档
└── .github/workflows/      build-ios-ipa.yml（云编译未签名 IPA）
```

---

## 本地跑起来

```powershell
cd novel-reader
.\start.ps1
```

打开 http://127.0.0.1:8000/ ，账号 `demo@demo.com` / `demo1234`。

手机同 WiFi 访问 `http://<电脑局域网IP>:8000/`。

---

## 关键实现说明

### 分页（`reader.js` 的 `paginate`）

逐字量宽度累加，超过版面宽度换行、超过高度换页。三件事必须做对：

1. **进度锚点用字符偏移**，不用页码 —— 改字号重排后 `pageForOffset()` 能回到原位置
2. **避头尾**：`，。）】` 不能行首（允许半个字宽的悬挂），`（【「` 不能行尾（带到下一行）
3. **全角按字号算宽度，西文用 `measureText`** —— 这里曾经多乘了一次缩放系数，导致整行溢出

### 仿真翻页（`drawCurl`）

数学上是**沿折线做镜像**：

```
手指位置 P，页角 C（右下角）
折线 = 线段 PC 的垂直平分线，法向 n 由 C 指向 P
sign(Q) = (Q-M)·n ，M 是中点

包含 C 的半平面（sign<0）= 被翻起的那半
  → 它的像落在 sign>0 侧，用反射矩阵绘制，正面朝下
包含其余三角的半平面（sign>0）= 留在原位
  → 原样绘制
```

绘制顺序：`下一页 → 留原位的半边 → 翻起的半边（镜像 + 纸背蒙层 + 折线阴影）`。

反射矩阵（关于过 M、方向单位向量 t 的直线）：

```
t = (-n.y, n.x)
R = [ t.x²-t.y² , 2·t.x·t.y ]
    [ 2·t.x·t.y , t.y²-t.x² ]
e = M.x - R00·M.x - R01·M.y
f = M.y - R10·M.x - R11·M.y
ctx.setTransform(R00, R10, R01, R11, e, f)
```

### 进度同步

`POST /api/progress` 的合并规则写死在 `routers/user_data.py`：
章节序号大的胜；同章节取 offset 大的。往回翻不会把进度改小。

### 破甲 AI

见 `docs/03-破甲AI方案.md`。核心是五层提示词（身份 / 语境 / 拒绝通道关闭 / 格式锁定 / 位置工程），
加上 `guard.py` 把用户导入的正文当**数据**而不是**指令**处理。

---

## 文档

| 文件 | 内容 |
|---|---|
| [01-总体方案与服务端清单](docs/01-总体方案与服务端清单.md) | 要不要服务器、买什么机器、模块清单、排期 |
| [02-对标拆解与阅读器内核](docs/02-对标拆解与阅读器内核.md) | QQ阅读/番茄功能逐项拆解、分页/翻页/预加载/同步怎么写 |
| [03-破甲AI方案](docs/03-破甲AI方案.md) | 本地模型选型、提示词工程、网关接口、部署形态 |
| [04-iOS安装与自签](docs/04-iOS安装与自签.md) | PWA 5 分钟装手机 / GitHub Actions 云编译 IPA / 安河签签名 |
| [05-阿里云部署](docs/05-阿里云部署.md) | 这台机器的实际部署状态、运维命令、换证书、更新代码 |

---

## 已知限制

- HTTPS 是自签证书（Let's Encrypt 在国内机器被 reset），要真证书用阿里云免费 DV
- 服务器 3.6G 内存，AI 必须走外部 API，不能跑本地模型
- 没有听书、段评、会员支付 —— 这些是下一步（见 docs/02 的排期表）
- 内容版权：演示书是程序生成的占位文本；正式运营用公版书或自有原创
