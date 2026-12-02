# OctoBBTools 架构设计

**OctoBBTools**（包名 `com.octoooo.octobbtools`，官网 `https://bbtools.octoooo.com`）是面向已刷入 AutoRoot V4 的 BlackBerry 10 手机的一站式工具箱，视觉遵循 OctoLab `www.octoooo.com` 官方 **Brand01 · 墨赭（宣纸 Light）** 设计体系：

> **常用的直接用，大的按需装。**

四个系统级能力（天气、地图、语音输入、系统邮箱）全部内置在 `OctoBBTools` 中，不增加主屏幕零散图标；三个独立应用里，轻量包（通话录音、BB10 VoLTE）随 BAR 内置离线安装，仅体积约 60.3 MiB 的「BB-Chromium」浏览器（`com.octoooo.bb10browser`）按需外部安装。

## 目录与打包策略（Schema v2）

构建时 `tools/package_lib.py` 从各上游仓库读取已验证产物并计算 SHA-256 写入 `catalog.json`，并将 5 项轻量包直接内置进 `OctoBBTools.bar`（总 BAR 约 **1.33 MB**）：

| 编号 | 名称 | 分区 | 类型 | 体积 | 打包方式 | 说明 |
| --- | --- | --- | --- | --- | --- | --- |
| `weather` | 系统天气 | 内置功能 | `patch` | ~11 KB | **内置** | 修复自带天气库与本地守护，点行直接打开系统天气 |
| `map` | 系统地图 | 内置功能 | `patch` | ~29 KB | **内置** | 修复自带地图瓦片/多路段路线规划、详情页 `libRenderEngine3d.so` 预览图、系统 `rimlocp` 室内定位与 `localsearchservice` 搜索/联想及 `placesservice` ACL，零改动 `/base` 且保留原版备份可还原 |
| `voice` | 语音输入 | 内置功能 | `patch` | ~16 KB | **内置** | 部署本机听写网关与 Dragon 重定向 + **内置设置页**（默认 Edge 免费免配置） |
| `email` | 系统邮箱 | 内置功能 | `tool` | 内置 | **内置** | **内置 Hub 邮箱向导**（QQ/163/126/Yeah/新浪/阿里云/自定义，直写系统 PIM） |
| `recorder` | 通话录音 | 扩展应用 | `app` | ~296 KB | **内置** | 离线一键安装/升级/打开 `com.octoooo.bb10recorder` |
| `volte` | BB10 VoLTE | 扩展应用 | `app` | ~695 KB | **内置** | 离线一键安装/升级/打开 `com.octoooo.bb10volte`（仅登记应用，不修改 `/radio`） |
| `browser` | BB-Chromium | 扩展应用 | `app` | ~60.3 MiB | **外部大包** | `com.octoooo.bb10browser`，放入 `/accounts/1000/shared/downloads/bb10-browser.bar` 后校验 SHA-256 安装 |

## 页面结构（Cascades 1.4 · `VisualStyle::Bright`）

- **主界面 (`main.qml`)**：原生 `TitleBar`（右侧 `OctoLab` 入口）+ 紧凑品牌状态栏 + `ToolListModel` 分组卡片列表（自定义 `itemType()` 返回 `"header"` / `"item"`），支持底部快捷键（`I / R / V / E / A`）、顶栏下划系统菜单、长按卡片重新修复/重装。
- **语音输入页 (`VoicePage.qml`)**：异步直连本机 `http://127.0.0.1:8766/settings.json`，选 `Edge` 时隐藏无关高级项，选 `DeepSeek / Azure / 自定义` 时按需展开。
- **系统邮箱页 (`EmailPage.qml`)**：展示系统 Hub 已有邮箱，主流预设默认 3 字段极简填写，高级收发服务器按需展开。
- **关于与赞赏页 (`AboutPage.qml`)**：OctoLab（千手实验室）介绍、官网/主页跳转与复制、“针对个人永久免费 · 暂不开源”声明及支付宝/微信自愿赞赏码。

## Root 通信、性能与开机自启

- **直连 `/bin/__root`（零常驻后台）**：`ToolsController` 使用完全异步的 `QProcess` 通过内存 stdin/stdout 管道按需调用 AutoRoot V4 提供的 `/bin/__root`（备选 `/base/bin/__root`），无需预装 `root_helper.py` 守护进程，也无需电脑脚本引导；安装重任务期间保持屏幕常亮，结束后恢复。
- **前端性能与冷启秒开**：启动时先渲染本地 `cache.json` / 内置目录并在事件循环后静默刷新；使用 `replace()` 原地刷新不闪屏；列表颜色提升至 `ListView` 属性避免滚动分配；`agent.py` 缓存 `/apps` 与启动脚本，地图库按精确偏移读取约 30 字节校验，拉起应用免二次全量扫描。
- **隐私与自启边界**：
  - 邮箱授权码经内存管道直接写入 root 私有 `0700` 目录 `/var/octobbtools/email.req` 并在 `finally` 中立即销毁，绝不接触共享存储或日志。
  - `/var/rootdata/install.sh` 仅在启用对应能力时保留 3 段独立钩子（`bb10-weather-boot2`、`bb10-map-boot-start`、`bb10-voice-boot-start`），工具箱本身零开机钩子。
  - 绝不修改 `/radio`，不卸载 `sys.appworld`，不 kill `sys.navigator`，不绕过系统首次权限弹窗。
