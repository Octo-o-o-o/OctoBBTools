# OctoBBTools — 黑莓 10 一站式原生工具箱

**中文** · [English](README.en.md) · [多语言贡献 / Translating](TRANSLATING.md)

> **常用的直接用，大的按需装。**  
> 面向已刷入 **AutoRoot V4** 的 BlackBerry 10（OS `10.3.3.3216`，适配 Q10 / Classic Q20 / Passport）的一体化原生 Cascades 工具箱，由 **[OctoLab（千手实验室）](https://octoooo.com)** 制作与维护。

- **项目官网与直接下载**：[bbtools.octoooo.com](https://bbtools.octoooo.com)
- **GitHub Releases**：[Octo-o-o-o/OctoBBTools/releases](https://github.com/Octo-o-o-o/OctoBBTools/releases)
- **配套开源项目**：[BB-Chromium（Chromium 120 浏览器）](https://github.com/Octo-o-o-o/BB-Chromium) · [BB10 验证器（2FA）](https://github.com/Octo-o-o-o/bb10-authenticator) · [BB10 VoLTE](https://github.com/Octo-o-o-o/bb10-volte) · [BB10 通话录音](https://github.com/Octo-o-o-o/bb10-call-recorder)
- **许可协议**：[PolyForm Noncommercial License 1.0.0](LICENSE)（个人与非商业用途永久免费，商业用途须另行付费授权）

---

## 核心能力（v1.0.0.26 · 6 项内置功能 + 4 款独立应用）

单个 **`octobbtools.bar`（约 1.50 MB）** 即装即用，无需预装后台常驻助手，也不增加工具箱自身的开机钩子。

### 01 · 六项内置系统功能（不给主屏幕添零散图标）

| 功能 | 说明 | 关键特性 |
| --- | --- | --- |
| **系统天气** | 恢复 BB10 自带天气应用与锁屏卡片实时联网 | 免账号、国内直连必应中国 + 高德反地理 + Open-Meteo HTTPS / met.no 多源兜底，禁用代理劫持并修复室内当前位置 IP 兜底、重启自动恢复 |
| **系统地图** | 恢复 BB10 自带地图定位、搜索与多路段路线规划 | 国内高德瓦片重采样到 WGS-84，与 GPS 蓝点、搜索和路线对齐（含台湾）；海外用 Bing。国内直连必应中国搜索 + 高德反地理 + Open-Meteo/OSRM 路线、`rimlocp` 室内定位、`localsearchservice` 联想与 `placesservice` ACL、详情页预览图，保留原版备份可还原 |
| **语音输入** | 在任意输入框长按物理键盘 `0` 键（Passport 长按语音键或点麦克风图标）说话转写 | 默认免费 Edge 引擎免填密钥开箱即用；内置设置页可随时切换 DeepSeek / Azure / 自定义接口 / **Google Gemini**（`gemini-3.5-transcribe` 智能听写：自动去口头禅、解析口误更正、整理标点；可填反向代理地址） |
| **系统邮箱** | 手机端免插电脑直连 BlackBerry Hub 邮箱 | 自动识别 QQ/Foxmail、163/VIP163/188、126/VIP126、Yeah、新浪（`.com`/`.cn`/VIP）、阿里云、139、189、搜狐、iCloud（587 STARTTLS）、Gmail 及腾讯/阿里/网易企业邮与自定义 `host:端口`，自动防「已发送」重复与脱敏错误提示；授权码经 root 私有内存管道直写后立刻销毁，不落共享存储 |
| **系统字体** | 替换系统常规与粗体中文为任意 TrueType (`.ttf`) 字体 | 自动校验 SFNT 表并对齐 `Monotype Hei GB18030` 名称表、零改只读 `/base` 分区（QNX `ln -sPf`）、支持常规双覆盖或独立粗体、开机只挂字体链接；换字体时等待系统重新拉起 Cascades 母进程，再重启设置与 Hub |
| **安装 BAR** | 在手机上选择任意用户 `.bar` 并安装或覆盖 | 扫描 downloads、documents、misc 和 SD 卡，也可浏览文件；显示包名和版本；升版、同版、降版都可装；已安装可打开；拒绝 `sys.`、`com.tcs.maps` 以及位于 `/base`、`/radio` 的系统应用 |

在 Q20 的 Hub 测试邮件中，随信内嵌图片可直接显示，远程图片需在正文中点击加载。

### 02 · 四款独立扩展应用（轻重分开装）

| 应用 | 包名 | 体积 / 版本 | 安装方式 |
| --- | --- | --- | --- |
| **通话录音** | `com.octoooo.bb10recorder` | ~289 KB · `0.1.0.3` | 随 BAR 内置，离线一键安装 / 打开（零联网权限） |
| **BB10 VoLTE** | `com.octoooo.bb10volte` | ~751 KB · `0.2.10.0` | 随 BAR 内置，离线一键安装 / 打开（工具箱绝不私自改动 `/radio` 基带） |
| **BB10 验证器** | `com.octoooo.bb10auth` | ~107 KB · `1.0.0.3` | 随 BAR 内置，离线一键安装 / 打开（独立桌面图标，运行时零联网免 Root，支持微距扫码、谷歌迁移码互导、休眠自动锁与 AES-256 加密备份） |
| **BB-Chromium** | `com.octoooo.bb10browser` | ~60.9 MiB · `2.2.0.5` | 按需外部大包：下载 `bb10-browser.bar` 放入手机 `downloads` 目录，工具箱校验 SHA-256 后离线安装 |

---

## 快速安装（普通用户）

> 前置要求：BlackBerry 10 系统版本 `10.3.3.3216`，且已完成 **AutoRoot V4**（开机重启后能看到顶部「Root 成功」提示）。尚未 Root 的新用户可先参考 [BB10 准备指南](https://bb10-volte.octoooo.com/guide.html#prepare)。

1. **下载安装包**：前往 [bbtools.octoooo.com](https://bbtools.octoooo.com) 或 [GitHub Releases](https://github.com/Octo-o-o-o/OctoBBTools/releases) 下载 `octobbtools.bar`（建议核对 `SHA256SUMS.txt`）。
2. **安装到手机**：在手机上通过 `BARinstaller` 直接安装，或通过电脑端 `Sachesi` / `blackberry-deploy` 侧载安装。
3. **打开并一键启用**：
   - 重启后请等待系统弹出「Root 成功」提示再打开 **OctoBBTools**；
   - 首次打开允许 BB10 共享文件与网络权限提示，点击底部 **「一键安装」** 即可自动启用天气、地图、语音输入，并离线安装通话录音、BB10 VoLTE 与 BB10 验证器；
   - 点击 **「系统邮箱」**、**「系统字体」** 或 **「安装 BAR」** 卡片即可按需配置 Hub 邮箱、自定义 `.ttf` 字体，或安装手机里的用户 `.bar`；
   - 如需安装 **BB-Chromium** 浏览器，从官网或 [BB-Chromium Releases](https://github.com/Octo-o-o-o/BB-Chromium/releases) 下载 `bb10-browser.bar` 放入手机 `downloads` 目录，回到工具箱点击 **BB-Chromium** 即可校验安装。

> 常用快捷键（实体键盘）：`I` 一键安装 · `R` 刷新状态 · `V` 语音输入 · `E` 系统邮箱 · `F` 系统字体 · `B` 安装 BAR · `A` 关于 OctoLab；长按支持修复或重装的项目可单独操作。安装 BAR 不参与一键安装。

---

## 安全与架构设计

- **免后台常驻，按需直连 Root**：原生 C++ `ToolsController` 通过完全异步的 `QProcess` 内存管道按需调用 AutoRoot V4 的 `u_root` / `__root`，无常驻守护进程、不占开机钩子，本地状态缓存冷启动约 `138 ms`。
- **完整指纹校验与防降级**：所有内置载荷与外部 `bb10-browser.bar` 安装前均严格比对精确字节数与 SHA-256；若手机已装同版或更新版本，自动跳过保护现有环境。
- **清晰的系统边界**：
  - 绝不修改 `/radio` 基带分区与只读 `/base` 分区；
  - 绝不卸载 `sys.appworld`，不触碰 `sys.navigator`；
  - 系统地图保留原版二进制备份，系统字体支持一键卸载挂载与清理缓存、秒级恢复原厂黑体；
  - 邮箱授权码与字体请求仅写入 root 私有 `0700` 目录（`/var/octobbtools/*.req`）并在执行结束的 `finally` 中立即销毁。

详细技术架构见 [DESIGN.md](DESIGN.md)。

---

## 仓库结构

```text
OctoBBTools/
├── app/
│   ├── build_app.py                  # Docker 容器化 BB10 NDK 构建与打包脚本
│   └── native/                       # BB10 Cascades 1.4 + Qt 4.8 C++ 原生客户端
│       ├── bar-descriptor.xml
│       ├── CMakeLists.txt
│       ├── src/                      # main.cpp / toolscontroller / voicecontroller / supportcontroller
│       └── assets/                   # main.qml / VoicePage / EmailPage / FontPage / BarPage / AboutPage / agent.py
├── tools/
│   ├── package_lib.py                # 10 项能力目录生成、SHA-256 计算与 BAR/ZIP 封装
│   ├── accept_phones.py              # Q10 / Q20 USB 真机端到端验收脚本
│   └── remote/                       # 设备侧状态探针与旧版清理辅助脚本
├── tests/
│   └── test_octobbtools.py           # 目录完整性、字体引擎、邮箱脱敏与包校验单元测试
├── website/                          # bbtools.octoooo.com 静态官网源码与构建脚本
├── DESIGN.md
└── LICENSE                           # PolyForm Noncommercial License 1.0.0
```

---

## 从源码构建与测试

### 1. 运行单元测试

```powershell
python -m unittest discover -s tests -v
```

### 2. 构建 `octobbtools.bar`（需 Docker）

`tools/package_lib.py` 会从本地关联上游仓库读取天气、地图、语音修复脚本以及通话录音、BB10 VoLTE、BB10 验证器、BB-Chromium 的已验证 BAR 包（可按需修改 `tools/package_lib.py` 中的本地路径指向你克隆的上游仓库），随后通过容器化 [`xiazy/blackberry10-toolchain`](https://github.com/xiazy/blackberry10-toolchain) 交叉编译并打包：

```powershell
# 从已发布版本获取与目录 SHA-256 一致的浏览器包
New-Item -ItemType Directory -Force dist/packages | Out-Null
Invoke-WebRequest https://github.com/Octo-o-o-o/BB-Chromium/releases/download/v2.2.0-build5/bb10-browser.bar -OutFile dist/packages/browser
python app\build_app.py
```

输出产物位于：
- `dist\octobbtools.bar`（主安装包，内置全部轻量修复、通话录音、VoLTE、验证器及 6 页原生 Cascades UI）
- `dist\octobbtools-install.zip`（`/var/rootdata/installer` 自动注册格式）
- `dist\packages\browser`（同步的 `BB-Chromium` 外部大包副本）

### 3. 构建与发布官网（`bbtools.octoooo.com`）

```powershell
cd website
npm run build    # 生成 website/dist（自动同步 octobbtools.bar、SHA256SUMS.txt 与 release.json）
npm run deploy   # 通过 Cloudflare Workers Static Assets 部署
```

### 4. 真机验收（Q10 / Q20）

手机需已刷入 AutoRoot V4 且开启开发模式。开发模式密码仅通过环境变量传入，绝不写入仓库：

```powershell
$env:BB10_DEV_PASSWORD = "你的开发模式密码"
python -u tools\accept_phones.py          # 验收全部已连接的 Q10 / Q20
python -u tools\accept_phones.py Q20      # 仅验收 Q20
python -u tools\accept_phones.py Q10      # 仅验收 Q10
```

---

## 许可协议与支持

本项目采用 **[PolyForm Noncommercial License 1.0.0](LICENSE)（个人非商业免费 + 商业付费双轨授权）**：

- **个人与非商业用途完全免费**：个人自用、学习研究、爱好者之间免费交流修改，以及教育、学术、公益等非商业用途均免费开放。
- **商业用途须事先付费授权**：未经 OctoLab 事先书面付费授权，严禁用于任何商业或营利目的（包括但不限于闲鱼/淘宝/社群付费代刷、代安装、代调试、预装或捆绑出售二手黑莓设备、直接或变相打包售卖软件/教程/网盘等）。如需商业授权，请联系 `octoooo@octoooo.com`。
- **自愿支持**：应用内「关于 OctoLab」页与官网提供自愿赞赏入口（支付宝 / 微信）。个人非商业使用无需付费；任何打赏仅代表个人心意支持，**不构成商业使用授权**。

## 致谢

- 感谢 [`xiazy/blackberry10-toolchain`](https://github.com/xiazy/blackberry10-toolchain) 提供容器化 BlackBerry 10 NDK 交叉编译环境
- 感谢 BB10 社区的 AutoRoot V4 方案与所有坚持折腾黑莓实体键盘的同好
