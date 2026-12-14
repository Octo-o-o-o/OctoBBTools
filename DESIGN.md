# OctoBBTools 架构设计

**OctoBBTools**（包名 `com.octoooo.octobbtools`，官网 `https://bbtools.octoooo.com`）是面向已刷入 AutoRoot V4 的 BlackBerry 10 手机的一站式工具箱，视觉遵循 OctoLab `www.octoooo.com` 官方 **Brand01 · 墨赭（宣纸 Light）** 设计体系：

> **常用的直接用，大的按需装。**

六项系统级能力（天气、地图、语音输入、系统邮箱、系统字体、安装 BAR）全部内置在 `OctoBBTools` 中，不增加主屏幕零散图标；四款独立应用里，轻量包（通话录音、BB10 VoLTE、BB10 验证器）随 BAR 内置离线安装，仅体积约 60.9 MiB 的「BB-Chromium」浏览器（`com.octoooo.bb10browser` `2.2.0.5`）按需外部安装。安装 BAR 只处理用户应用，不覆盖系统包。

## 目录与打包策略（Schema v2）

构建时 `tools/package_lib.py` 从各上游仓库读取已验证产物并计算 SHA-256 写入 `catalog.json`，并将 6 项轻量包直接内置进 `OctoBBTools.bar`（总 BAR 约 **1.50 MB**）：

| 编号 | 名称 | 分区 | 类型 | 体积 | 打包方式 | 说明 |
| --- | --- | --- | --- | --- | --- | --- |
| `weather` | 系统天气 | 内置功能 | `patch` | ~21 KB | **内置** | 修复自带天气库与本地守护（含国内直连、代理绕过、室内定位兜底），点行直接打开系统天气 |
| `map` | 系统地图 | 内置功能 | `patch` | ~37 KB | **内置** | 高德瓦片重采样到 WGS-84，使国内（含台湾）路网与 GPS、搜索和路线对齐；并修复多路段路线、详情页预览图、`rimlocp` 室内定位、`localsearchservice` 搜索联想与 `placesservice` ACL。零改动 `/base`，保留原版备份可还原 |
| `voice` | 语音输入 | 内置功能 | `patch` | ~19 KB | **内置** | 部署本机听写网关与 Dragon 重定向 + **内置设置页**（默认 Edge 免费免配置） |
| `email` | 系统邮箱 | 内置功能 | `tool` | 内置 | **内置** | **内置 Hub 邮箱向导**（QQ/Foxmail/163/VIP163/188/126/Yeah/新浪/阿里云/139/189/搜狐/iCloud/Gmail/腾讯·阿里·网易企业邮/自定义 `host:端口`，自动防已发送重复，直写系统 PIM） |
| `font` | 系统字体 | 内置功能 | `tool` | 内置 | **内置** | **内置中文系统字体引擎**：校验 `.ttf` 结构、对齐 SFNT `name` 表（`Monotype Hei GB18030`）、落盘 `/var/octobbtools_fonts` 并通过 QNX `ln -sPf` 挂载至 `MHeiM/MHeiB`（零改 `/base`），支持常规+可选独立粗体、开机只挂字体链接；已在运行时只重启 `/bin/cascades /dev/cascades` 并等待启动器拉起新进程，再重启设置与 Hub |
| `bar` | 安装 BAR | 内置功能 | `tool` | 内置 | **内置** | 扫描本机 `.bar` 或用文件选择器另选，读取清单后经现有 Root 安装器安装。用户应用允许新装、升版、同版和降版，已安装可打开；拒绝 `sys.`、`com.tcs.maps`，以及目录位于 `/base` 或 `/radio` 的系统应用 |
| `recorder` | 通话录音 | 扩展应用 | `app` | ~289 KB | **内置** | 离线一键安装/升级/打开 `com.octoooo.bb10recorder`（`0.1.0.3`） |
| `volte` | BB10 VoLTE | 扩展应用 | `app` | ~751 KB | **内置** | 离线一键安装/升级/打开 `com.octoooo.bb10volte`（`0.2.10.0`，仅登记应用，不修改 `/radio`） |
| `auth` | BB10 验证器 | 扩展应用 | `app` | ~107 KB | **内置** | 离线一键安装/升级/打开 `com.octoooo.bb10auth`（`1.0.0.3`，独立桌面图标、零联网/运行时免 Root 两步验证客户端，兼容谷歌验证器迁移码与休眠锁定） |
| `browser` | BB-Chromium | 扩展应用 | `app` | ~60.9 MiB | **外部大包** | `com.octoooo.bb10browser`（`2.2.0.5`，完整多媒体/全屏视频/下载管理/原生文件上传），放入 `/accounts/1000/shared/downloads/bb10-browser.bar` 后校验 SHA-256 安装 |

## 页面结构（Cascades 1.4 · `VisualStyle::Bright`）

- **主界面 (`main.qml`)**：标题栏只显示产品名；列表摘要显示全局就绪数，刷新与批量安装时显示对应进度文字。内置功能和扩展应用使用 Cascades 分组标题和原生列表分隔线。每行显示名称、状态、说明与操作按钮；单项安装、更新和重装在按钮原位显示活动指示器，以工具 ID 关联任务。保留键盘快捷键、可用项目的长按重装及下拉菜单中的关于入口。
- **安装 BAR 页 (`BarPage.qml`)**：扫描共享存储与 SD 卡中的 `.bar`，也可浏览文件。选中后显示应用名、包名、版本、体积、路径和手机已装版本，再安装、覆盖或打开用户应用。
- **语音输入页 (`VoicePage.qml`)**：异步直连本机 `http://127.0.0.1:8766/settings.json`，选 `Edge` 时隐藏无关高级项，选 `DeepSeek / Azure / 自定义` 时按需展开。
- **系统邮箱页 (`EmailPage.qml`)**：展示系统 Hub 已有邮箱，主流预设默认 3 字段极简填写，高级收发服务器按需展开。
- **系统字体页 (`FontPage.qml`)**：展示当前生效字体与重启持久状态，自动扫描共享存储与 SD 卡 `.ttf` 并支持原生 `FilePicker` 浏览，可选单独指定粗体 `.ttf`，支持一键应用、重启设置/Hub/浏览器立即生效与确认弹窗一键还原原厂黑体。
- **关于与赞赏页 (`AboutPage.qml`)**：OctoLab（千手实验室）介绍、官网 / GitHub 源码 / 主页跳转与复制、PolyForm Noncommercial 1.0.0 开源协议与个人非商业免费声明及支付宝/微信自愿赞赏码。

## 发布与网盘

每次发布新版本，除 GitHub Release 和官网 `https://bbtools.octoooo.com` 外，还要把这一版放到百度网盘的新文件夹，不覆盖旧版目录。文件夹名用 `OctoBBTools-<版本号>`，放在 `C:\LifeSpace\bbq10\网盘上传\` 下再上传。文件夹里保留 `octobbtools.bar`、单独的验证器包、当前配套的 `bb10-browser.bar`、`Sachesi2.0.4-Windows.zip`、`SHA256SUMS.txt` 和 `安装说明.txt`。校验与当次官网发行包一致。

上传完成后，在当次回复里直接给出最新网盘地址、提取码、有效期和这一版的更新说明。不要只给 GitHub 或官网链接。分享按永久有效创建。

## Root 通信、性能与开机自启

- **直连 `/bin/__root`（零常驻后台）**：`ToolsController` 使用完全异步的 `QProcess` 通过内存 stdin/stdout 管道按需调用 AutoRoot V4 提供的 `/base/bin/u_root` / `/bin/__root`，私有配置在 `umask 077` 下写入后切换 `umask 022` 执行 `agent.py` 并每次冷启重申 `pathtrust`，确保系统服务目录均为 `0755` 可遍历；无需预装 `root_helper.py` 守护进程，也无需电脑脚本引导；安装重任务期间保持屏幕常亮，结束后恢复。
- **前端性能与冷启秒开**：启动时先按 `catalog.json` 动态核对本地 `cache.json` 秒开渲染并在事件循环后静默刷新；使用 `replace()` 原地刷新不闪屏；`agent.py` 缓存 `/apps` 与启动脚本，安装扩展应用时递归 `pathtrust` 全部可执行文件与 ELF 动态库，一键安装逐项隔离异常不中断，拉起应用失败时自动回退系统 launcher 控制通道。
- **隐私与自启边界**：
  - 邮箱授权码、字体请求和 BAR 路径均经内存管道直接写入 root 私有 `0700` 目录（`/var/octobbtools/email.req` / `font.req` / `bar.req`）并在 `finally` 中立即销毁，绝不接触共享存储或日志。
  - 开机自启全部走 AutoRoot V4 原生 `/var/addons/*/init/start.sh`（`bb10-weather`、`bb10-map`、`bb10-voice-input`、`bb10-font`），由 `btool` 在解锁 `pathtrust` 并信任 `__root` / `u_root` 后拉起；绝不向 `/var/rootdata/install.sh` 注入提前调用 `__root` 的钩子（避免触发 QNX `procnto` 的 `OB_UNTRUSTED` 对象缓存毒化导致旧版 VoLTE 等应用无法识别 Root），并在启动时自动清理历史版本残留钩子；`ToolsController` 在 AutoRoot V4 完成信任前不提前执行 `u_root` / `__root`。
  - 绝不修改 `/radio` 或只读 `/base` 分区，不卸载 `sys.appworld`，不 kill `sys.navigator`，不绕过系统首次权限弹窗。
