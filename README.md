<p align="center">
  <img src=".github/images/icon.svg" alt="Playwright" width="140" />
</p>

<h1 align="center">Playwright 渲染引擎</h1>

<p align="center">
  将 <strong>HTML + CSS</strong> 渲染为 <strong>PNG 图片</strong> 的 UniBot 渲染引擎
</p>

<p align="center">
  <code>🖼️ HTML 渲染</code>
  <code>🌐 真实浏览器内核</code>
  <code>🎨 现代 CSS 支持</code>
  <code>⚙️ 可配置</code>
</p>

---

基于 [Playwright](https://playwright.dev/python/) 驱动真实浏览器内核（Chromium / Firefox / WebKit）渲染 HTML+CSS 为 PNG 字节，支持现代 CSS 特性、复杂布局与高清输出。

- **类型**：`renderer`
- **注册名**：`playwright`
- **版本对应**：兼容 UniBot `>= 2.0.0rc0`
- **依赖**：`playwright`（由框架自动同步）

## ✨ 功能一览

| 能力 | 说明 |
|------|------|
| 🖼️ **HTML → PNG** | 接收 HTML+CSS，输出 PNG 字节流 |
| 🌐 **真实浏览器内核** | 基于 Chromium / Firefox / WebKit，完整支持现代 CSS |
| 🎨 **高清输出** | 通过 `device_scale_factor` 控制清晰度（默认 2x） |
| 🧵 **异步友好** | 全程使用 Playwright 异步 API，不阻塞事件循环 |
| ⚙️ **可配置** | 浏览器类型、视口、清晰度、等待时间均可调 |

---

## 📦 安装

支持两种安装方式：

**通过 UniBot 插件市场安装**：

1. 在 WebUI 的「插件市场」中搜索 `Playwright`。
2. 选择最新版本并点击安装，之后在「扩展管理」中启用。

**手动安装**：

将扩展目录放入 `Extensions/Playwright/`，然后在 `Config/Extensions.toml` 中启用：

```toml
[Playwright]
enabled = true
```

> 💡 **首次使用需选择浏览器内核**：在扩展配置中选择 `browser_type`（推荐 `chromium`），
> 选择后扩展会在后台自动安装对应浏览器内核，不阻塞启动；安装完成后渲染引擎自动就绪，无需手动执行命令。
> 安装期间调用渲染会提示「正在后台安装中，请稍后再试」。

## ⚙️ 配置

启用后可在 WebUI 扩展管理面板修改配置，或直接编辑 `Config/Extensions/Playwright.toml`：

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `browser_type` | （空） | 浏览器内核类型：`chromium` / `firefox` / `webkit`，**需自行选择**，选择后会自动安装对应浏览器，推荐使用 `chromium` |
| `viewport_width` | `800` | 渲染视口宽度（像素，100–4096） |
| `viewport_height` | `0` | 渲染视口高度（像素，0 表示自适应内容高度） |
| `device_scale_factor` | `2.0` | 设备像素比（1.0–4.0），越大图片越清晰 |
| `wait_ms` | `200` | 页面加载后额外等待时间（毫秒，0–10000），用于等待字体/图片等异步资源 |
| `download_mirror` | `https://cdn.npmmirror.com/binaries/playwright` | 浏览器内核下载镜像源（对应 `PLAYWRIGHT_DOWNLOAD_HOST`），默认使用国内 npmmirror 镜像，下载失败时自动回退官方源；留空则使用官方源 |

在 `Config.toml` 的 `[image]` 段中确认渲染引擎指向本扩展：

```toml
[image]
# 是否启用图片模式（开启后消息将以图片形式发送）
mode = true
# 渲染引擎，即本扩展注册名
renderer = "playwright"
# 模板包：template 扩展的 id
template = "Default"
```

> 引擎缺失或初始化失败时，框架会自动回退到默认引擎 `html2pic`，并输出告警日志。

## 🖼️ 工作原理

框架的 `RendererManager` 是唯一渲染入口，本扩展实现 `BaseRenderer` 三要素：

1. **`setup()`** — 启动 Playwright 并复用浏览器实例，避免每次渲染重复启动。
2. **`render(html, css)`** — 在独立页面中加载 HTML+CSS，等待资源加载后截图返回 PNG 字节。
3. **`shutdown()`** — 关闭浏览器并释放 Playwright 资源。

渲染调用由框架统一编排，自动附带**并发上限**与**单次渲染超时**（默认 60 秒）。

## 📁 目录结构

```
Extensions/Playwright/
├── Extension.toml      # 清单：声明 renderer 类型、注册名与 Python 依赖
└── Extension/
    ├── __init__.py     # 入口：注册 PlaywrightRenderer 渲染引擎
    └── Config.py       # 配置模型（PlaywrightConfig）
```

## 🛠 故障排查

| 现象 | 可能原因 | 处理 |
|------|---------|------|
| 提示「渲染引擎 playwright 不可用」 | 扩展未启用或依赖缺失 | 确认 `Config/Extensions.toml` 已启用，检查日志中依赖同步信息 |
| 提示「尚未选择浏览器内核」 | `browser_type` 未配置 | 在扩展配置中选择浏览器内核（推荐 `chromium`） |
| 自动安装浏览器失败 | 镜像源与官方源均不可用，或权限不足 | 检查 `download_mirror` 配置，或手动执行 `playwright install chromium`（或对应内核） |
| 图片模式不生效 | `[image].mode` 未开启 | 将 `Config.toml` 的 `[image].mode` 设为 `true` |
| 渲染超时 | 页面结构复杂或系统负载高 | 检查日志中的超时告警，适当拆分渲染内容或调大 `wait_ms` |
| 图片模糊 | `device_scale_factor` 过低 | 调大 `device_scale_factor`（如 2.0 或 3.0） |

## 📤 发布到 UniBot 插件市场

1. **打包**：将扩展目录压缩为 zip，**确保 zip 根目录包含 `Extension.toml`**（zip 根即扩展目录，不要多套一层文件夹）。
2. **发布**：上传 zip 到 GitHub Release。
3. **登记**：在扩展注册表（JSON 索引文件）中登记条目，包含元信息与 Release 资产地址（含 SHA-256 校验和），用户即可在 WebUI「插件市场」搜索并安装。

> 安装时系统会校验 zip 根目录与清单中的 `id` 一致，并拒绝绝对路径、`../` 路径与符号链接，因此打包务必以扩展目录为根。
