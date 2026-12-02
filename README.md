# OctoBBTools

黑莓 10（已刷入 AutoRoot V4）一站式工具箱，包名 `com.octoooo.octobbtools`，官网 <https://bbtools.octoooo.com>。

> **授权声明**：针对个人用户永久免费使用；本项目暂不开源，仅限个人非商业自用，请勿用于商业分发或转售。

## 核心特性（v1.0.0.11）

- **单文件即装即用（免装后台助手）**：通过异步 `QProcess` 直接调用 AutoRoot V4 原生入口（自动适配 `u_root` / `__root`），无需预装常驻守护进程，也不增加工具箱自身的开机钩子；用户只需安装单个 `octobbtools.bar`（约 1.36 MB）即可全部在手机上完成配置。
- **五项内置系统能力（不占额外桌面图标）**：系统天气、系统地图（含系统级室内基站/Wi-Fi 定位、`localsearchservice` 实时联想与 `placesservice` 权限修复、详情页 `libRenderEngine3d.so` 预览图及完整多路段路线规划）、语音输入（含条件展开设置页，默认 Edge 免费免配置）、系统邮箱（内置 BlackBerry Hub PIM 邮箱向导，授权码走 root 私有内存管道，用完即焚）、**系统字体**（支持本机任意 TrueType `.ttf` 替换常规/粗体中文，自动校验并对齐 SFNT `name` 表，零改只读 `/base` 分区，支持重启持久、一键重启应用生效与一键还原原厂黑体）。
- **三款独立应用（轻重分开装）**：通话录音（`0.1.0.3`，289 KB，内置离线安装）、BB10 VoLTE（`0.2.8.0`，678 KB，内置离线安装）、BB-Chromium（`com.octoooo.bb10browser` `2.0.0.6`，约 60.4 MiB，完整多媒体/全屏视频/下载管理/原生文件上传支持，放入手机 `downloads/bb10-browser.bar` 后离线校验安装）。
- **原生 BB10 浅色视觉与流畅体验**：对齐 `www.octoooo.com` **Brand01 · 墨赭（宣纸 Light）** 配色（`VisualStyle::Bright` + 赤铜主色 `#9E4B2E / #B76546`）；冷启动缓存秒开（~138 ms），支持顶部下划菜单、实体键盘快捷键（`I / R / V / E / F / A`）、长按卡片单独重装及内置 OctoLab 关于/赞赏页。

详细设计见 [DESIGN.md](DESIGN.md)。

## 官网构建与发布（`bbtools.octoooo.com`）

```powershell
cd website
npm run build    # 生成 dist/（自动同步 octobbtools.bar、SHA256SUMS.txt 与 release.json）
npm run deploy   # 通过 Cloudflare Workers Static Assets 发布到 bbtools.octoooo.com
```

## 构建与单元测试

```powershell
python -m unittest tests\test_octobbtools.py -v
python app\build_app.py
```

产物输出到：
- `dist\octobbtools.bar`（主安装包，已内置天气、地图、语音、邮箱、字体、录音、VoLTE 轻量能力 + 5 页原生 UI 与赞赏码资源）
- `dist\octobbtools-install.zip`（用于 `/var/rootdata/installer` 自动注册）
- `dist\packages\browser`（60.4 MiB BB-Chromium `2.0.0.6` 外部包；用户也可直接从官网下载 `bb10-browser.bar` 放入手机 `downloads` 目录供工具箱离线校验安装）

## 真机开发验收（Q10 / Q20）

手机需已刷入 AutoRoot V4 且开启开发模式。开发模式密码仅通过环境变量传入，绝不写入仓库：

```powershell
$env:BB10_DEV_PASSWORD = "开发模式密码"
python -u tools\accept_phones.py          # 验收全部已连接的 Q10 / Q20
python -u tools\accept_phones.py Q20      # 仅验收 Q20
python -u tools\accept_phones.py Q10      # 仅验收 Q10
```

> 首次安装 `com.octoooo.octobbtools` 并打开时，BB10 系统会弹出一次权限确认框（共享文件与网络权限），在手机屏幕点击允许即可。
