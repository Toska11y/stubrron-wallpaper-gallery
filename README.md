# Stubrron壁纸展台

> **轻量、私密、零云端上传的 Windows 本地壁纸图库管理、版本对比、桌面模拟与一键应用工具**  
> **在线仓库**：https://github.com/Toska11y/stubrron-wallpaper-gallery  
> **核心技术栈**：Python 3 标准库 `HTTPServer` · SQLite 元数据索引 · Pillow 缩略图与无损格式转换 · `pywebview` 原生桌面壳（含浏览器 App 模式自动降级）· Win32 `SystemParametersInfoW` · `Send2Trash` 回收站安全删除 · 原生零构建前端

---

## 一、项目简介

**Stubrron壁纸展台**（应用名：*蕾姆壁纸馆*）专为高频整理与筛选高清本地壁纸的 Windows 用户设计。它直接监听本地壁纸目录，以清透的冰蓝粉白极简图库界面提供 **递归自动入库、防半写入稳定检测、标签与多版本对比、桌面图标与任务栏实景模拟、一键设置为 Windows 系统桌面** 等完整工作流。

应用坚持 **100% 本地闭环**：仅监听 `127.0.0.1` 回环端口，所有原图、索引数据库与缩略图均留存本机，零外部 CDN 依赖、零云端上传；首页不填充任何虚构示例图，未放入壁纸时提供清晰空态引导。

---

## 二、核心功能矩阵

| 使用场景 | 核心能力 |
| :--- | :--- |
| **自动化入库** | 支持挂载多个壁纸文件夹与递归扫描子目录；后台约每 3 秒增量扫描，结合文件大小与 `mtime` 跨扫描稳定校验及图像解码验证，杜绝抓取“正在写入的半成品文件”；自动生成最大 640px 宽缓存缩略图 |
| **多维格式兼容** | 原生支持 `JPG/JPEG`、`PNG`、`WebP`、`BMP`、`TIFF`、`GIF`；TIFF 自动生成无损 PNG 预览副本（绝不改动原图）；GIF 应用为桌面时自动提取静态帧；设为桌面时生成兼容 Windows 的 BMP 缓存并仅保留最近 3 份 |
| **检索与筛选** | 关键词搜索、多种排序、横竖屏方向与分辨率尺寸筛选、网格缩略图大小调节、收藏与待挑选快捷标签页 |
| **标签与批量整理** | 支持多选批量打标签、编辑标题 / 备注 / 来源、支持可选侧车元数据文件（`image.ext.json`）在首次入库时自动导入 |
| **高清检视与版本对比** | 全屏灯箱支持缩放、1:1 原尺寸、拖拽平移、键盘方向键切换；支持手动将同一作品的原图 / 高清图 / 裁切图关联为版本组，使用对比滑块同屏检视细节（仅关联元数据，不合并或覆盖原图） |
| **桌面模拟与一键应用** | 内置示例图标与任务栏的桌面布局模拟器（不读取真实桌面文件）；支持 `填充 / 适应 / 拉伸 / 居中 / 平铺` 5 种适配模式，调用 Win32 `SystemParametersInfoW` 一键设为桌面并记录成功应用历史 |
| **安全文件操作** | 一键复制原图路径、在资源管理器中定位选中文件、经确认弹窗后通过 `Send2Trash` 移入系统回收站（失败即提示，绝不回退为永久删除） |

---

## 三、系统架构与安全边界

```mermaid
flowchart LR
    DIRS["本地壁纸监视目录\n壁纸/ & 自定义文件夹\n(含可选 image.ext.json)"]
    SCAN["后台稳定文件扫描器\nlibrary.py (SQLite + Pillow)"]
    HTTP["本地 HTTP 服务\nserver.py (127.0.0.1)\nX-App-Token + Host/Origin 校验"]
    WIN["Windows 系统集成\nwindows_integration.py\nSystemParametersInfoW / Send2Trash"]
    SHELL["桌面窗口壳 desktop.py\npywebview 原生窗体\n(缺 WebView2 自动降级浏览器 App)"]

    DIRS --> SCAN
    SCAN <--> HTTP
    HTTP <--> WIN
    HTTP <--> SHELL
```

- **仅回环监听与令牌校验**：服务严格绑定 `127.0.0.1`，HTML 模板启动时动态注入随机 `<meta name="api-token">`，所有写接口强制校验 `X-App-Token` 请求头及 `Host`/`Origin`，拒绝通配符 CORS。
- **零路径穿越**：前端仅能通过索引后的媒体 ID 访问 `/media/{id}`，禁止凭任意文件系统路径读取磁盘文件。
- **优雅降级防闪退**：启动时优先拉起 `pywebview` 原生桌面窗口；若目标 Windows 电脑缺少 WebView2 运行时，自动降级以无地址栏浏览器应用窗口打开，确保跨机稳定可用。

---

## 四、快速启动指南

### 方式 1：免安装 Python 一键启动（推荐）
将项目完整下载/解压至本地任意文件夹，直接双击以下任一入口即可：
- **`RemWallpaper.exe`**（独立打包可执行程序，开箱即用）；
- **`启动stubrron壁纸馆.vbs`**（智能优先启动内置 `RemWallpaper.exe`，无 exe 时自动回退至本地 `.venv` 源码运行）。

### 方式 2：源码方式安装依赖并运行
首次运行双击 **`安装依赖并启动.cmd`**（自动创建 `.venv`、安装 `requirements.txt` 并启动应用），或在 PowerShell 中手动运行：
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe desktop.py
```

### 方式 3：浏览器调试服务（用于前端界面检查）
```powershell
.\.venv\Scripts\python.exe server.py --port 8766
```
打开浏览器访问 `http://127.0.0.1:8766`。

### 第一次使用步骤
1. 将处理好的静态壁纸放入项目根目录下的 **`壁纸/`** 文件夹，或在界面「文件夹管理」中添加已有壁纸目录；
2. 等待片刻自动扫描入库，单击查看右侧详情抽屉、双击进入全屏高清灯箱；
3. 在顶部或详情选择桌面适配模式，点击「设为桌面」即可即时生效。

---

## 五、可选侧车元数据协议（`image.ext.json`）

如配合外部画质修复或批处理脚本导出壁纸，可在图片同目录放置同名 `.json` 侧车文件（例如 `等雨停-高清.png` 旁放 `等雨停-高清.png.json`），首次入库时会自动导入初始元数据（后续在界面内的手动编辑优先级更高，不会被覆盖）：

```json
{
  "title": "等雨停",
  "tags": ["插画", "雨天", "横屏"],
  "group": "等雨停-作品01",
  "version_label": "高清版",
  "notes": "保留原图，核对画面细节",
  "source": ""
}
```

---

## 六、开发测试、打包与目录结构

项目包含 **28 项隔离自动化测试**（涵盖扫描稳定检测、SQLite 元数据 CRUD、版本组、安全令牌、偏好配置与 Windows 壁纸写入边界模拟，测试使用隔离临时目录，绝不修改本机真实桌面）：

```powershell
.\.venv\Scripts\pip.exe install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

如需重新打包独立可执行文件 `RemWallpaper.exe`，可执行根目录 **`build_exe.cmd`**（使用 `RemWallpaper.spec` / `RemWallpaperPortable.spec`）。

### 目录结构

```text
stubrron-wallpaper-gallery/
├── RemWallpaper.exe              # Windows 免安装便携主程序
├── 启动stubrron壁纸馆.vbs         # 智能一键启动脚本（优先 exe，回退 .venv）
├── 安装依赖并启动.cmd             # 源码环境首次一键安装与启动脚本
├── build_exe.cmd                 # PyInstaller 打包构建脚本
├── desktop.py                    # pywebview 桌面壳与 WebView2 缺失降级引擎
├── server.py                     # 127.0.0.1 本地 HTTP API 服务与令牌鉴权
├── library.py                    # SQLite 索引库、稳定文件后台扫描与 Pillow 缩略图引擎
├── windows_integration.py        # Win32 壁纸设置、资源管理器定位与回收站安全删除
├── CONTRACT.md                   # 前后端 HTTP API 契约与视觉交互规范
├── requirements.txt              # 运行时依赖（Pillow / pywebview / Send2Trash）
├── requirements-dev.txt          # 开发测试依赖（pytest 等）
├── web/                          # 冰蓝粉白极简图库前端（index.html / app.js / style.css / assets/）
├── tests/                        # 28 项后端、验收、偏好与启动自动化测试
└── 壁纸/                         # 默认壁纸监视目录（初始为空，放入图片自动入库）
```

### 数据与备份说明
- 运行时生成的索引数据库与缩略图缓存统一存放于 `data/`（已被 `.gitignore` 排除，首次运行自动重建）；
- 备份时关闭应用，备份 `data/` 与你的壁纸目录即可；从监视列表移除目录仅停止跟踪，绝不删除磁盘原图。
