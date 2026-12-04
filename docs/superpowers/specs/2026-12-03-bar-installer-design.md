# 工具箱内置本机 BAR 安装

## 目标

在 OctoBBTools 里提供 BAR Installer 的本机安装能力：扫描手机上的 `.bar`，也可以用文件选择器另选一个，显示应用名、包名和版本后，通过现有 Root 安装通道安装。用户应用允许新装、升版、同版和降版。已安装的用户应用可以打开。系统包不能安装。

不做在线目录、下载、卸载，也不给任意 BAR 做 SHA-256 白名单。

## 入口

主列表「内置功能」在系统字体后面增加工具项：

| 字段 | 值 |
| --- | --- |
| `id` | `bar` |
| `title` | 安装 BAR |
| `section` | `system` |
| `kind` | `tool` |
| `bundled` | true |
| `invoke_target` | 空 |
| `sha256` | 空 |
| `size` | 0 |

`tools/package_lib.py` 的源列表、`app/native/assets/catalog.json`，以及 `agent.py` 的 `ALLOWED_ORDER` 使用同一顺序：`weather`、`map`、`voice`、`email`、`font`、`bar`、`recorder`、`volte`、`auth`、`browser`。

`describe()` 对 `bar` 固定返回 `state=ready`、`action_label=安装`、`detail=从手机里选择 .bar 并安装`。主列表的 `inspect` 不扫描 `.bar`。因此这项始终显示「可用」，并且和其他工具一样不参与「一键安装」。长按这张卡片不触发重装。

点卡片，或在主界面按 `B`，都打开独立页。刷新主列表时仍可进入，规则与系统邮箱、系统字体相同。底栏动作复用 `asset:///icons/ic_install.png`，不新增图标。导航与 `showFont()` 相同：只在主页时 `push` 新页，然后立即刷新列表。

`README.md` 和 `DESIGN.md` 改为六项内置功能，并写上这一项。不改应用版本号，不改官网和录屏材料。

## 页面

新增 `BarPage.qml`，底色、卡片和字体页一致。标题为「安装 BAR」。底栏有「刷新列表」（`R`）和「浏览文件」。忙碌时两个动作都不可用。

页面上方一行状态。下面列出扫描结果，每行包含应用名、版本、缩短路径和状态。点一行选中并展开详情：应用名、包名、版本、体积、路径、手机已装版本。

状态只有四种：

| 状态 | 含义 | 按钮 |
| --- | --- | --- |
| `absent` | 可读的用户 BAR，手机未安装 | 安装 |
| `installed` | 可读的用户 BAR，手机已安装 | 覆盖安装、打开 |
| `system` | 系统包 | 无 |
| `invalid` | 超大、不是 BAR，或清单缺字段 | 无 |

没有结果时，状态行说明可以用「浏览文件」选择。选中 `com.octoooo.octobbtools` 时，详情里额外说明：覆盖安装工具箱后，当前界面可能会被系统换掉。

文件选择器沿用字体页：`FileType::Other`，过滤器 `*.bar` 和 `*.BAR`，目录依次尝试 `downloads`、共享存储根和 SD 卡根。

## 扫描与路径

扫描目录和字体扫描使用同一深度规则。数字是 `scan_font_candidates()` 的 `max_depth`：`2` 包含该目录及其直接子目录里的文件，`1` 只包含该目录直接存放的文件。跳过符号链接和点开头的条目，同一真实路径只保留一次。

| 目录 | 深度 |
| --- | --- |
| `/accounts/1000/shared/downloads` | 2 |
| `/accounts/1000/shared/documents` | 2 |
| `/accounts/1000/shared/misc` | 1 |
| `/accounts/1000/removable/sdcard/downloads` | 2 |
| `/accounts/1000/removable/sdcard` | 1 |

扫描最多返回 40 项，按上述目录顺序，目录内按文件名排序。无法读取和系统包也计入这 40 项。第 41 项及以后不读取。状态行在达到上限时说明只显示前 40 个。

合法路径必须同时满足：

- 去掉 `file://` 前缀后是绝对路径，且不含 NUL。
- `realpath` 位于 `/accounts/1000/shared/` 或 `/accounts/1000/removable/` 之下。
- 是普通文件，扩展名忽略大小写后为 `.bar`。
- 文件大小小于或等于 256 MB，即 `268435456` 字节。超过此值不打开文件。

浏览选中的文件只要通过路径检查，就额外加入结果；它不受 40 项上限限制。真实路径已在列表中时不重复添加，只选中那一行。

256 MB 以内的文件只从 zip 读取 `META-INF/MANIFEST.MF`。显示名按 `Application-Name`、`Entry-Point-Name`、文件名的顺序取第一个非空值。包名和版本分别取 `Package-Name`、`Package-Version`。现有 `headers()` 继续只保留 `Package-*` 与 `Application-*`；BAR 解析另外读取第一条 `Entry-Point-Name`。

手机已装版本用现有 `installed_version(package_name)`。查找目录使用 `find_dir(package_name + ".")`，所以 `com.foo` 不会命中 `com.foobar.*`。

## 系统包

满足任一条即是系统包，状态为 `system`，不能安装，也不能从这一页打开：

1. `Package-Name` 以 `sys.` 开头。
2. `Package-Name` 等于 `com.tcs.maps`。
3. 手机已有同名应用，且应用目录的 `realpath` 是 `/base`、`/radio`，或以 `/base/`、`/radio/` 开头；或者该目录的 `st_dev` 与 `/base` 或 `/radio` 相同。已有目录但无法 `stat` 时也拒绝，原因是无法确认它是不是系统应用。

其余用户应用，包括 `com.octoooo.octobbtools`，不论手机上的版本比 BAR 旧、相同还是新，都允许安装。

## 动作与数据流

代理增加三个动作。同一时间仍只有一个代理任务。`/var/octobbtools/bar.req` 只由当前任务读取，并在 `finally` 中删除，成功和失败都删。

`bar-status` 只做扫描。请求文件如果存在，内容是 UTF-8 的一行路径，取去掉首尾空白后的第一行作为要额外检查的绝对路径。控制器超时 30 秒。这个动作为只读，不点亮常亮。

`bar-install` 的请求文件是要安装的绝对路径，格式与上面的一行路径相同，缺失即失败。通过路径、清单和系统包检查后，复用现有安装步骤：临时 `package.zip`、`/var/rootdata/installer`、PPS 结果、成功后 `pathtrust`，并在 `finally` 删除临时目录。临时包装清单的 `Package-Id` 仍是 `octobb-` 加随机串；包名和版本使用 BAR 清单，不使用目录项 id，也不做目录 SHA-256 校验。安装器若返回 `actual_name`，它必须等于清单包名。安装后已注册版本按现有 `version_key()` 与清单版本比较，必须相等。控制器超时 360 秒，代理等待安装器最多 300 秒。这是会改动系统的任务，沿用现有的屏幕常亮。

`bar-open` 的包名不走现有 `[a-z-]` 目录项校验。控制器和代理都要求包名匹配 `^[A-Za-z][A-Za-z0-9._-]{0,127}$`，并且中间不含 `..`。系统包拒绝打开。已安装的用户应用按 `/apps/<包名>.*` 走现有 launcher 控制通道。控制器超时 20 秒。

代理代码保持 Python 3.2 语法。

候选 JSON 字段：`path`、`filename`、`size`、`name`、`package_name`、`version`、`installed_version`、`status`、`reason`。`reason` 只在 `system` 和 `invalid` 时非空。

`bar-status` 成功时还返回 `truncated` 和 `message`。浏览路径不合法时保留已经扫到的结果，`ok` 仍为 true，原因放在 `message`。`bar-install` 和 `bar-open` 失败时 `ok` 为 false，原因放在 `error`。

目录内原有应用继续用目录项 id 作为临时包装清单的 `Package-Name`。只有这次新增的用户 BAR 安装才把 BAR 自己的包名和版本写进包装清单，避免改动已经验证过的通话录音、VoLTE、验证器和浏览器安装。

## 失败

以下情况返回一句中文原因，不改已安装应用：

- 本机 Root 尚未就绪。
- 路径不在共享存储或存储卡。
- 文件超过 256 MB。
- 不是有效的 BAR。
- 清单缺少包名或版本。
- 这是系统应用，不能覆盖。
- 无法确认已安装应用是不是系统应用。
- 缺少系统安装器。
- 安装结果不是成功，原因附带安装器返回的结果。
- 安装结果和清单包名不一致。
- 安装后版本与清单不一致。
- 尚未安装就要求打开。
- 包名含有不允许的字符。

界面绕过按钮直接调用安装或打开时，代理仍执行同一套拒绝。

## 测试

在 `tests/test_octobbtools.py` 用临时目录和只含 `META-INF/MANIFEST.MF` 的 zip 做单元测试。不调用真机安装器。

覆盖这些行为：

- 扫描深度、符号链接、点文件、40 项上限，以及浏览文件不受上限限制且不重复。
- 显示名回退顺序，缺包名或版本、损坏 zip 标为 `invalid`。
- 超过 256 MB（`268435456` 字节）的文件不打开，大小刚好等于上限的文件允许读取清单。
- `sys.`、`com.tcs.maps`、位于 `/base` 或 `/radio` 的已装应用被拒绝；已有目录却不能 `stat` 时拒绝。
- 用户包在未安装、已装旧版、同版、已装新版时都允许安装。
- 路径白名单拒绝相对路径、`/base`、`/etc` 和 `/var`。
- 包名正则拒绝空串、斜线、以点开头的 `..`，以及中间含有 `..` 的名字。
- `bar.req` 在成功和失败路径都会删除。
- 目录顺序包含 `bar`，且它是 `system` / `tool`。
- 现有断言里写死的九项顺序同步改为十项。

## 不包含

- 浏览或下载 barinstaller.online。
- 卸载应用。
- 安装或打开系统包。
- 把用户 BAR 写入工具箱目录或计算发布用 SHA-256。
- 修改 `/base`、`/radio`，或新增开机钩子。
- 改版本号、官网和录屏。
