#include "toolscontroller.h"

#include <bb/cascades/Application>
#include <bb/cascades/ScreenIdleMode>
#include <bb/cascades/Window>
#include <bb/cascades/pickers/FilePickerMode>
#include <bb/cascades/pickers/FileType>
#include <bb/data/JsonDataAccess>
#include <bb/system/InvokeReplyError>
#include <bb/system/InvokeRequest>
#include <bb/system/InvokeTargetReply>
#include <QCoreApplication>
#include <QCryptographicHash>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QRegExp>
#include <QTextStream>
#include <QUuid>
#include <QVariantMap>

static const char *kSharedDir = "/accounts/1000/shared/misc/octobbtools";
static const int kMaxStdout = 512 * 1024;
static const int kMaxStderr = 4 * 1024;
static const char *kEmailPresets[] = {
    "auto", "qq", "163", "126", "yeah", "sina", "aliyun",
    "139", "189", "sohu", "icloud", "gmail",
    "exmail_qq", "qiye_aliyun", "qiye_163", "custom"
};

static QString zh(const char *utf8)
{
    return QString::fromUtf8(utf8);
}

static void trace(const QString &text)
{
    QDir().mkpath(QString::fromLatin1(kSharedDir));
    QFile log(QString::fromLatin1(kSharedDir) + "/debug-ui.txt");
    const QIODevice::OpenMode mode = (log.size() > 65536)
        ? (QIODevice::WriteOnly | QIODevice::Truncate)
        : (QIODevice::WriteOnly | QIODevice::Append);
    if (!log.open(mode)) return;
    QTextStream out(&log);
    out.setCodec("UTF-8");
    out << text << "\n";
}

static void setScreenAwake(bool awake)
{
    bb::cascades::Application *app = bb::cascades::Application::instance();
    if (app && app->mainWindow()) {
        app->mainWindow()->setScreenIdleMode(
            awake ? bb::cascades::ScreenIdleMode::KeepAwake
                  : bb::cascades::ScreenIdleMode::Normal);
    }
}

static bool isAutoRootBinaryTrustedForExec(const QString &binPath)
{
    // On AutoRoot V4, NEVER execute u_root or __root before btool has trusted them.
    // Executing an untrusted regular file once causes QNX procnto to cache OB_UNTRUSTED
    // (0x800000) on its OBJECT_MEM_FD and reject all later execve calls with EPERM.
    if (!QFile::exists("/var/rootdata/install.sh") || QFile::exists("/tmp/root.done")) {
        return true;
    }
    QFile log("/tmp/root_install_x.log");
    if (!log.open(QIODevice::ReadOnly)) {
        return false;
    }
    const QByteArray body = log.read(65536);
    if (binPath.endsWith("/u_root")) {
        return body.contains("'/base/bin/u_root': trusted");
    }
    if (binPath.endsWith("/__root")) {
        return body.contains("'/base/bin/__root': trusted");
    }
    return false;
}

static QStringList collectRootBinaries(const QString &preferred)
{
    QStringList list;
    const char *candidates[] = {
        "/base/bin/u_root",
        "/bin/u_root",
        "/bin/__root",
        "/base/bin/__root",
        0
    };
    if (!preferred.isEmpty() && QFileInfo(preferred).isExecutable()
            && isAutoRootBinaryTrustedForExec(preferred)) {
        list << preferred;
    }
    for (int i = 0; candidates[i]; ++i) {
        const QString p = QString::fromLatin1(candidates[i]);
        if (!list.contains(p) && QFileInfo(p).isExecutable()
                && isAutoRootBinaryTrustedForExec(p)) {
            list << p;
        }
    }
    return list;
}

ToolsController::ToolsController(QObject *parent)
    : QObject(parent),
      m_items(new ToolListModel(this)),
      m_barItems(new ToolListModel(this)),
      m_fontPicker(0),
      m_barPicker(0),
      m_fontPickIsBold(false),
      m_process(this),
      m_rootCandidateIdx(0),
      m_agentSynced(false),
      m_retriedMissingAgent(false),
      m_timedOut(false),
      m_jobRunning(false),
      m_activeTimeoutMs(30000),
      m_activeMutating(false),
      m_activeSilent(false),
      m_hasPendingJob(false),
      m_pendingTimeoutMs(30000),
      m_pendingMutating(false),
      m_pendingSilent(false),
      m_emailLoaded(false),
      m_fontActive(false),
      m_fontCanRestore(false),
      m_fontBootEnabled(false),
      m_fontLoaded(false),
      m_barLoaded(false),
      m_barCanInstall(false),
      m_barCanOpen(false),
      m_allReady(false),
      m_canInstallAll(false),
      m_busy(false),
      m_refreshing(false),
      m_initialized(false)
{
    m_statusText = zh("正在准备工具箱…");
    m_readySummary = zh("待检测");
    m_emailStatusText = zh("正在读取系统 Hub 邮箱…");
    m_emailAccountsText = "";
    m_fontStatusText = zh("正在读取系统字体状态…");
    m_fontDetailText = zh("原厂中文黑体 (Monotype Hei GB18030)");
    m_barStatusText = zh("未发现 .bar，可点浏览文件选择。");

    connect(&m_process, SIGNAL(started()), this, SLOT(onProcessStarted()));
    connect(&m_process, SIGNAL(readyReadStandardOutput()), this, SLOT(onProcessStdout()));
    connect(&m_process, SIGNAL(readyReadStandardError()), this, SLOT(onProcessStderr()));
    connect(&m_process, SIGNAL(finished(int,QProcess::ExitStatus)),
            this, SLOT(onProcessFinished(int,QProcess::ExitStatus)));
    connect(&m_process, SIGNAL(error(QProcess::ProcessError)),
            this, SLOT(onProcessError(QProcess::ProcessError)));

    m_deadline.setSingleShot(true);
    connect(&m_deadline, SIGNAL(timeout()), this, SLOT(onProcessTimeout()));
}

QString ToolsController::assetPath(const QString &name) const
{
    const QStringList roots = QStringList()
        << QCoreApplication::applicationDirPath() + "/../assets/" + name
        << QCoreApplication::applicationDirPath() + "/assets/" + name
        << QDir::currentPath() + "/assets/" + name
        << "app/native/assets/" + name;
    for (int i = 0; i < roots.size(); ++i) {
        if (QFile::exists(roots.at(i))) return QFileInfo(roots.at(i)).absoluteFilePath();
    }
    return roots.at(0);
}

QByteArray ToolsController::readAsset(const QString &name, QString *error) const
{
    QFile file(assetPath(name));
    if (!file.open(QIODevice::ReadOnly)) {
        if (error) *error = zh("找不到内置文件 ") + name;
        return QByteArray();
    }
    const QByteArray data = file.readAll();
    if (data.isEmpty() || data.size() > 200000) {
        if (error) *error = name + zh(" 无法读取");
        return QByteArray();
    }
    return data;
}

bool ToolsController::ensureAssetsLoaded(QString *error)
{
    if (!m_cachedAgent.isEmpty() && !m_cachedCatalog.isEmpty()) {
        return true;
    }
    m_cachedAgent = readAsset("agent.py", error);
    if (m_cachedAgent.isEmpty()) return false;
    m_cachedCatalog = readAsset("catalog.json", error);
    if (m_cachedCatalog.isEmpty()) return false;
    QCryptographicHash hasher(QCryptographicHash::Sha1);
    hasher.addData(m_cachedAgent);
    hasher.addData("\n--\n");
    hasher.addData(m_cachedCatalog);
    m_agentStamp = hasher.result().toHex().left(16);
    return true;
}

QByteArray ToolsController::randomBoundary(const QByteArray &avoid1, const QByteArray &avoid2) const
{
    QByteArray token;
    do {
        QString raw = QUuid::createUuid().toString();
        raw.remove('{').remove('}').remove('-');
        token = ("OCTO_EOF_" + raw.left(16)).toLatin1();
    } while (avoid1.contains(token) || avoid2.contains(token));
    return token;
}

void ToolsController::show(const QString &status, const QString &notice)
{
    m_statusText = status;
    m_notice = notice;
    emit changed();
}

void ToolsController::initialize()
{
    if (m_initialized) return;
    m_initialized = true;
    if (!loadStatusCache()) {
        loadInitialRows();
    }
    submitJob("inspect", QString(), 90000, false, false, QByteArray(), true);
}

bool ToolsController::loadStatusCache()
{
    const QString path = QString::fromLatin1(kSharedDir) + "/cache.json";
    const QString verPath = QString::fromLatin1(kSharedDir) + "/cache.ver";
    QFile verFile(verPath);
    if (!verFile.open(QIODevice::ReadOnly)) return false;
    const QString cachedVer = QString::fromLatin1(verFile.readAll()).trimmed();
    verFile.close();
    if (cachedVer != appVersion()) return false;

    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) return false;
    const QByteArray raw = file.readAll();
    file.close();
    if (raw.isEmpty() || raw.size() > 131072) return false;

    QString catErr;
    const QByteArray catRaw = readAsset("catalog.json", &catErr);
    if (catRaw.isEmpty()) return false;
    bb::data::JsonDataAccess catJson;
    const QVariantList catItems = catJson.loadFromBuffer(catRaw).toMap().value("items").toList();
    if (catJson.hasError() || catItems.isEmpty()) return false;
    QStringList expectedIds;
    for (int i = 0; i < catItems.size(); ++i) {
        expectedIds << catItems.at(i).toMap().value("id").toString();
    }

    bb::data::JsonDataAccess json;
    const QVariantMap map = json.loadFromBuffer(raw).toMap();
    if (json.hasError() || !map.value("ok").toBool()) return false;
    const QVariantList cachedItems = map.value("items").toList();
    if (cachedItems.size() != expectedIds.size()) return false;
    for (int i = 0; i < cachedItems.size(); ++i) {
        if (cachedItems.at(i).toMap().value("id").toString() != expectedIds.at(i)) {
            return false;
        }
    }
    applyItemsResult(map, raw, true);
    return true;
}

void ToolsController::saveStatusCache(const QByteArray &jsonLine)
{
    const QString dir = QString::fromLatin1(kSharedDir);
    QDir().mkpath(dir);
    const QString tmp = dir + "/cache.json.tmp";
    const QString dst = dir + "/cache.json";
    QFile file(tmp);
    if (!file.open(QIODevice::WriteOnly | QIODevice::Truncate)) return;
    file.write(jsonLine);
    file.close();
    QFile::remove(dst);
    QFile::rename(tmp, dst);
    QFile verFile(dir + "/cache.ver");
    if (verFile.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
        verFile.write(appVersion().toLatin1());
        verFile.close();
    }
}

void ToolsController::loadInitialRows()
{
    QString err;
    const QByteArray raw = readAsset("catalog.json", &err);
    if (raw.isEmpty()) return;
    bb::data::JsonDataAccess json;
    const QVariantMap catalog = json.loadFromBuffer(raw).toMap();
    const QVariantList items = catalog.value("items").toList();
    if (items.isEmpty()) return;

    QVariantList rows;
    bool seenSystem = false;
    bool seenApp = false;
    for (int i = 0; i < items.size(); ++i) {
        const QVariantMap src = items.at(i).toMap();
        const QString section = src.value("section").toString();
        if (section == "system" && !seenSystem) {
            QVariantMap h;
            h.insert("row_type", "header");
            h.insert("section_title", zh("内置功能"));
            rows.append(h);
            seenSystem = true;
        } else if (section == "app" && !seenApp) {
            QVariantMap h;
            h.insert("row_type", "header");
            h.insert("section_title", zh("扩展应用"));
            rows.append(h);
            seenApp = true;
        }
        QVariantMap row = src;
        row.insert("row_type", "item");
        row.insert("state", "checking");
        row.insert("status_badge", zh("待检测"));
        row.insert("display_detail", QString());
        row.insert("action_label", zh("待检测"));
        row.insert("is_ready", false);
        row.insert("is_primary_cta", false);
        rows.append(row);
    }
    updateRowsInPlace(rows);
    m_statusText = zh("正在核对本机功能状态…");
    m_readySummary = zh("待检测");
    emit changed();
}

void ToolsController::refresh()
{
    submitJob("inspect", QString(), 40000, false, false, QByteArray(), false);
}

void ToolsController::installAll()
{
    if (m_busy || !m_canInstallAll) return;
    if (m_refreshing) {
        emit toastMessage(zh("正在核对本机状态，请稍候…"));
        return;
    }
    submitJob("install-all", QString(), 900000, true, false, QByteArray(), false);
}

void ToolsController::openVoice()
{
    emit openVoicePage();
}

void ToolsController::openEmail()
{
    emit openEmailPage();
}

void ToolsController::openFont()
{
    emit openFontPage();
}

void ToolsController::installVoice()
{
    if (m_busy) return;
    submitJob("reinstall", "voice", 120000, true, false, QByteArray(), false);
}

void ToolsController::invokeAppTarget(const QString &id, const QString &title, const QString &target)
{
    bb::system::InvokeRequest request;
    request.setTarget(target);
    request.setAction("bb.action.OPEN");
    bb::system::InvokeTargetReply *reply = m_invoke.invoke(request);
    if (!reply) {
        if (id == "weather") {
            show(title, zh("无法启动系统天气，请从主屏幕打开天气"));
            return;
        }
        trace("invoke-null-fallback " + id);
        emit toastMessage(zh("正在打开 ") + title);
        submitJob("open", id, 20000, false, false, QByteArray(), false);
        return;
    }
    reply->setProperty("octo_item_id", id);
    reply->setProperty("octo_item_title", title);
    connect(reply, SIGNAL(finished()), this, SLOT(onInvokeFinished()));
    trace("invoke-sent " + target);
    emit toastMessage(zh("正在打开 ") + title);
}

void ToolsController::onInvokeFinished()
{
    bb::system::InvokeTargetReply *reply = qobject_cast<bb::system::InvokeTargetReply *>(sender());
    if (!reply) return;
    const bb::system::InvokeReplyError::Type err = reply->error();
    const QString id = reply->property("octo_item_id").toString();
    reply->deleteLater();
    if (id == "weather") {
        trace("weather-invoke-result " + QString::number(int(err)));
        if (err != bb::system::InvokeReplyError::None)
            show(reply->property("octo_item_title").toString(), zh("无法启动系统天气，请从主屏幕打开天气"));
        return;
    }
    if (err != bb::system::InvokeReplyError::None && !id.isEmpty()) {
        trace("invoke-err-fallback " + id + " code=" + QString::number(int(err)));
        submitJob("open", id, 20000, false, false, QByteArray(), false);
    }
}

void ToolsController::activate(const QVariantList &indexPath)
{
    if (m_busy || indexPath.isEmpty()) return;
    const QVariantMap item = m_items->data(indexPath).toMap();
    if (item.value("row_type").toString() != "item") return;

    const QString id = item.value("id").toString();
    const QString title = item.value("title").toString();
    const QString state = item.value("state").toString();
    if (id.isEmpty() || state == "checking") return;
    if (state == "unavailable") {
        const QString detail = item.value("detail").toString();
        show(title + zh(" 缺少原装应用"), detail);
        emit toastMessage(detail.isEmpty() ? zh("缺少系统原装应用，无法启用") : detail);
        return;
    }
    if (m_refreshing && id != "email" && id != "font" && id != "bar") {
        emit toastMessage(zh("正在核对本机状态，请稍候…"));
        return;
    }

    if (id == "email") {
        emit openEmailPage();
        return;
    }
    if (id == "font") {
        emit openFontPage();
        return;
    }
    if (id == "bar") {
        emit openBarPage();
        return;
    }
    if (id == "voice" && (state == "installed" || state == "newer_on_phone")) {
        emit openVoicePage();
        return;
    }

    if (state == "installed" || state == "newer_on_phone") {
        const QString target = item.value("invoke").toString();
        if (!target.isEmpty()) {
            invokeAppTarget(id, title, target);
            return;
        }
        emit toastMessage(zh("正在打开 ") + title);
        submitJob("open", id, 20000, false, false, QByteArray(), false);
        return;
    }

    if (id == "browser" && (state == "absent" || state == "upgrade") && !item.value("external_ready").toBool()) {
        emit browserGuideNeeded();
        return;
    }

    submitJob("install", id, 240000, true, false, QByteArray(), false);
}

void ToolsController::reinstallItem(const QVariantList &indexPath)
{
    if (m_busy || indexPath.isEmpty()) return;
    if (m_refreshing) {
        emit toastMessage(zh("正在核对本机状态，请稍候…"));
        return;
    }
    const QVariantMap item = m_items->data(indexPath).toMap();
    if (item.value("row_type").toString() != "item") return;
    const QString id = item.value("id").toString();
    const QString state = item.value("state").toString();
    if (id.isEmpty() || state == "checking" || id == "email" || id == "font" || id == "bar") return;
    if (state == "unavailable") {
        const QString detail = item.value("detail").toString();
        show(zh("缺少系统原装应用"), detail);
        emit toastMessage(detail.isEmpty() ? zh("缺少系统原装应用") : detail);
        return;
    }
    if (state == "newer_on_phone") {
        emit toastMessage(zh("手机已安装更新版本，已跳过重装以避免降级"));
        return;
    }
    if (id == "browser" && !item.value("external_ready").toBool()) {
        emit browserGuideNeeded();
        return;
    }
    submitJob("reinstall", id, 240000, true, false, QByteArray(), false);
}

void ToolsController::submitJob(const QString &action, const QString &itemId, int timeoutMs,
                                bool mutating, bool forceSyncAssets,
                                const QByteArray &reqPayload, bool silent)
{
    if (action != "inspect" && action != "install" && action != "reinstall"
            && action != "install-all" && action != "open"
            && action != "email-status" && action != "email-add"
            && action != "font-status" && action != "font-apply"
            && action != "font-restore" && action != "font-restart-apps"
            && action != "bar-status" && action != "bar-install"
            && action != "bar-open") {
        return;
    }
    if ((action == "install" || action == "reinstall" || action == "open")
            && itemId.contains(QRegExp("[^a-z-]"))) {
        return;
    }

    if (m_jobRunning) {
        if (!m_activeMutating && !m_pendingMutating && action != "inspect") {
            m_hasPendingJob = true;
            m_pendingAction = action;
            m_pendingItemId = itemId;
            m_pendingTimeoutMs = timeoutMs;
            m_pendingMutating = mutating;
            m_pendingSilent = silent;
            m_pendingPayload = reqPayload;
            if (mutating && !m_busy) {
                m_busy = true;
                emit changed();
            }
        }
        return;
    }

    const bool isEmailAction = (action == "email-status" || action == "email-add");
    const bool isFontAction = action.startsWith("font-");
    const bool isBarAction = action.startsWith("bar-");
    if (action == "bar-open" && (itemId.contains("..")
            || !QRegExp("^[A-Za-z][A-Za-z0-9._-]{0,127}$").exactMatch(itemId))) {
        m_barNotice = zh("包名含有不允许的字符。");
        emit barChanged();
        return;
    }

    m_rootCandidates = collectRootBinaries(m_workingRootBin);
    m_rootCandidateIdx = 0;
    if (m_rootCandidates.isEmpty()) {
        const QString msg = zh("请先确认已刷入 AutoRoot V4，并在开机后等待系统弹出“Root 成功”提示，再点底部“刷新状态”。");
        if (isEmailAction) {
            m_emailStatusText = zh("本机 Root 尚未就绪");
            m_emailNotice = msg;
            emit emailChanged();
        } else if (isFontAction) {
            m_fontStatusText = zh("本机 Root 尚未就绪");
            m_fontNotice = msg;
            emit fontChanged();
        } else if (isBarAction) {
            m_barStatusText = zh("本机 Root 尚未就绪");
            m_barNotice = msg;
            emit barChanged();
        } else {
            show(zh("本机 Root 权限尚未就绪"), msg);
        }
        return;
    }
    const QString rootBin = m_rootCandidates.at(0);

    QString assetErr;
    if (!ensureAssetsLoaded(&assetErr)) {
        if (isEmailAction) {
            m_emailNotice = assetErr;
            emit emailChanged();
        } else if (isFontAction) {
            m_fontNotice = assetErr;
            emit fontChanged();
        } else if (isBarAction) {
            m_barNotice = assetErr;
            emit barChanged();
        } else {
            show(zh("无法读取内置组件"), assetErr);
        }
        return;
    }

    const bool writeFull = forceSyncAssets || !m_agentSynced;
    QByteArray command;
    command = "unset PYTHONOPTIMIZE PYTHONINSPECT PYTHONSTARTUP PYTHONUSERBASE PYTHONPATH PYTHONHOME LD_PRELOAD ENV BASH_ENV\n"
              "export PATH=/proc/boot:/bin:/usr/bin:/sbin:/usr/sbin:/base/bin:/base/usr/bin\n"
              "export LD_LIBRARY_PATH=/base/usr/lib:/base/lib:/base/lib/dll:/radio/lib:/radio/lib/dll:/radio/usr/lib:/proc/boot\n"
              "export PYTHONHOME=/usr PYTHONDONTWRITEBYTECODE=1\n"
              "export PYTHONPATH=/usr/lib/python32.zip:/usr/lib/python3.2/lib-dynload\n"
              "umask 077\n";
    if (writeFull) {
        const QByteArray bnd = randomBoundary(m_cachedAgent, m_cachedCatalog);
        command.append(
            "[ -d /var/octobbtools ] || mkdir -m 700 /var/octobbtools\n"
            "[ -d /var/octobbtools ] || exit 73\n"
            "STAMP=\"");
        command.append(m_agentStamp);
        command.append("\"\n"
            "CUR=$(cat /var/octobbtools/agent.stamp 2>/dev/null)\n"
            "if [ \"$CUR\" != \"$STAMP\" ] || [ ! -f /var/octobbtools/agent.py ] || [ ! -f /var/octobbtools/catalog.json ]; then\n"
            "cat > /var/octobbtools/agent.py << '");
        command.append(bnd);
        command.append("'\n");
        command.append(m_cachedAgent);
        if (!command.endsWith('\n')) command.append('\n');
        command.append(bnd);
        command.append("\ncat > /var/octobbtools/catalog.json << '");
        command.append(bnd);
        command.append("'\n");
        command.append(m_cachedCatalog);
        if (!command.endsWith('\n')) command.append('\n');
        command.append(bnd);
        command.append("\necho \"$STAMP\" > /var/octobbtools/agent.stamp\nfi\n"
                       "/proc/boot/pathtrust !/var/octobbtools/agent.py || exit 75\n");
    } else {
        command.append("[ -f /var/octobbtools/agent.py ] && [ -f /var/octobbtools/catalog.json ] || { echo OCTO_AGENT_MISSING; exit 74; }\n");
    }

    if ((action == "email-add" || action == "font-apply"
            || action == "bar-status" || action == "bar-install") && !reqPayload.isEmpty()) {
        const char *reqFile = "/var/octobbtools/email.req";
        if (action == "font-apply") {
            reqFile = "/var/octobbtools/font.req";
        } else if (action == "bar-status" || action == "bar-install") {
            reqFile = "/var/octobbtools/bar.req";
        }
        const QByteArray rbnd = randomBoundary(reqPayload, QByteArray());
        command.append("[ -d /var/octobbtools ] || mkdir -m 700 /var/octobbtools\n"
                       "cat > ");
        command.append(reqFile);
        command.append(" << '");
        command.append(rbnd);
        command.append("'\n");
        command.append(reqPayload);
        if (!command.endsWith('\n')) command.append('\n');
        command.append(rbnd);
        command.append("\n");
    }

    command.append("umask 022\n/usr/bin/python3.2 -B /var/octobbtools/agent.py ");
    command.append(action.toAscii());
    if (action == "inspect" && silent) command.append(" --resume-weather");
    if (!itemId.isEmpty()) {
        command.append(' ');
        command.append(itemId.toAscii());
    }
    command.append("\nexit $?\n");

    m_command = command;
    m_stdout.clear();
    m_stderr.clear();
    m_timedOut = false;
    m_jobRunning = true;
    m_activeAction = action;
    m_activeItemId = itemId;
    m_activeTimeoutMs = timeoutMs;
    m_activeMutating = mutating;
    m_activeSilent = silent;
    m_activePayload = reqPayload;
    m_busy = mutating;
    m_refreshing = !mutating;

    if (mutating) {
        setScreenAwake(true);
    }

    QStringList env;
    env << "PATH=/proc/boot:/bin:/usr/bin:/sbin:/usr/sbin:/base/bin:/base/usr/bin"
        << "LD_LIBRARY_PATH=/base/usr/lib:/base/lib:/base/lib/dll:/radio/lib:/radio/lib/dll:/radio/usr/lib:/proc/boot"
        << "LANG=C" << "TERM=dumb";
    m_process.setEnvironment(env);
    m_process.setProcessChannelMode(QProcess::SeparateChannels);
    m_deadline.start(timeoutMs);
    m_process.start(rootBin, QStringList(), QIODevice::ReadWrite);
    trace("queued " + action + (itemId.isEmpty() ? "" : (" " + itemId)));

    if (action == "email-status") {
        if (!m_emailLoaded) {
            m_emailStatusText = zh("正在读取系统 Hub 邮箱…");
        }
        m_emailNotice = "";
        emit changed();
        emit emailChanged();
    } else if (action == "email-add") {
        m_emailNotice = zh("正在写入系统邮箱，请稍候…");
        emit changed();
        emit emailChanged();
    } else if (action == "font-status") {
        if (!m_fontLoaded) {
            m_fontStatusText = zh("正在扫描本机字体与状态…");
        }
        m_fontNotice = "";
        emit changed();
        emit fontChanged();
    } else if (action == "font-apply") {
        m_fontNotice = zh("正在校验 TrueType 结构并对齐字体表，请稍候…");
        emit changed();
        emit fontChanged();
    } else if (action == "font-restore") {
        m_fontNotice = zh("正在还原原厂黑体并清理缓存，请稍候…");
        emit changed();
        emit fontChanged();
    } else if (action == "font-restart-apps") {
        m_fontNotice = zh("正在重启设置、Hub 与浏览器等应用…");
        emit changed();
        emit fontChanged();
    } else if (action == "bar-status") {
        if (!m_barLoaded) {
            m_barStatusText = zh("正在扫描手机里的 BAR…");
        }
        m_barNotice = "";
        emit changed();
        emit barChanged();
    } else if (action == "bar-install") {
        m_barNotice = zh("正在安装，请稍候…");
        emit changed();
        emit barChanged();
    } else if (action == "bar-open") {
        m_barNotice = zh("正在打开…");
        emit changed();
        emit barChanged();
    } else if (action == "inspect") {
        if (!m_activeSilent) {
            show(zh("正在刷新手机状态…"), "");
        } else {
            emit changed();
        }
    } else if (action == "open") {
        emit changed();
    } else if (action == "install-all") {
        show(zh("正在一键安装全部可用项，请稍候…"), "");
    } else {
        show(zh("正在执行本机安装与校验，请稍候…"), "");
    }
}

void ToolsController::onProcessStarted()
{
    m_process.write(m_command);
    m_process.closeWriteChannel();
}

void ToolsController::onProcessStdout()
{
    const QByteArray chunk = m_process.readAllStandardOutput();
    if (m_stdout.size() + chunk.size() <= kMaxStdout) {
        m_stdout.append(chunk);
    }
}

void ToolsController::onProcessStderr()
{
    const QByteArray chunk = m_process.readAllStandardError();
    if (m_stderr.size() < kMaxStderr) {
        m_stderr.append(chunk.left(kMaxStderr - m_stderr.size()));
    }
}

void ToolsController::onProcessTimeout()
{
    if (!m_jobRunning) return;
    m_timedOut = true;
    m_process.kill();
}

void ToolsController::onProcessError(QProcess::ProcessError error)
{
    if (!m_jobRunning || error != QProcess::FailedToStart) return;
    if (m_rootCandidateIdx + 1 < m_rootCandidates.size()) {
        m_rootCandidateIdx++;
        const QString nextBin = m_rootCandidates.at(m_rootCandidateIdx);
        trace("root-fallback " + nextBin);
        m_stdout.clear();
        m_stderr.clear();
        m_deadline.start(m_activeTimeoutMs);
        m_process.start(nextBin, QStringList(), QIODevice::ReadWrite);
        return;
    }
    m_deadline.stop();
    m_command.clear();
    m_activePayload.clear();
    trace("root-start-failed " + m_activeAction + " " + m_process.errorString());
    finishJob(false, QByteArray(),
              zh("无法调用本机 Root，请确认已刷入 AutoRoot V4 并等到开机 Root 成功提示后再试"));
}

void ToolsController::onProcessFinished(int exitCode, QProcess::ExitStatus exitStatus)
{
    Q_UNUSED(exitCode);
    Q_UNUSED(exitStatus);
    if (!m_jobRunning) return;
    m_deadline.stop();
    onProcessStdout();
    onProcessStderr();

    if (m_timedOut) {
        m_command.clear();
        m_activePayload.clear();
        trace("root-timeout " + m_activeAction);
        finishJob(false, QByteArray(), zh("本机执行超时，请稍后重试"));
        return;
    }

    if (m_stdout.contains("OCTO_AGENT_MISSING") && !m_retriedMissingAgent) {
        m_retriedMissingAgent = true;
        m_agentSynced = false;
        m_command.clear();
        const QString action = m_activeAction;
        const QString itemId = m_activeItemId;
        const int timeoutMs = m_activeTimeoutMs;
        const bool mutating = m_activeMutating;
        const bool silent = m_activeSilent;
        const QByteArray payload = m_activePayload;
        m_jobRunning = false;
        m_busy = false;
        m_refreshing = false;
        setScreenAwake(false);
        submitJob(action, itemId, timeoutMs, mutating, true, payload, silent);
        return;
    }

    m_retriedMissingAgent = false;

    const int marker = m_stdout.lastIndexOf("OCTO_JSON ");
    if (marker < 0) {
        if (m_rootCandidateIdx + 1 < m_rootCandidates.size()) {
            m_rootCandidateIdx++;
            const QString nextBin = m_rootCandidates.at(m_rootCandidateIdx);
            trace("root-retry-next " + nextBin);
            m_stdout.clear();
            m_stderr.clear();
            m_deadline.start(m_activeTimeoutMs);
            m_process.start(nextBin, QStringList(), QIODevice::ReadWrite);
            return;
        }
        m_command.clear();
        m_activePayload.clear();
        trace("root-no-json " + m_activeAction + " stderr=" + QString::fromUtf8(m_stderr.left(120)).trimmed());
        QString detail = QString::fromUtf8(m_stdout.left(180)).trimmed();
        if (detail.isEmpty()) {
            detail = zh("本机 Root 执行未返回结果，请确认开机 Root 成功提示已出现后再试");
        }
        finishJob(false, QByteArray(), detail);
        return;
    }

    m_command.clear();
    m_activePayload.clear();
    if (m_rootCandidateIdx >= 0 && m_rootCandidateIdx < m_rootCandidates.size()) {
        m_workingRootBin = m_rootCandidates.at(m_rootCandidateIdx);
    }
    m_agentSynced = true;
    const QByteArray rest = m_stdout.mid(marker + 10);
    const int eol = rest.indexOf('\n');
    const QByteArray jsonLine = (eol >= 0 ? rest.left(eol) : rest).trimmed();
    finishJob(true, jsonLine, QString());
}

void ToolsController::finishJob(bool ok, const QByteArray &jsonLine, const QString &errorText)
{
    const QString action = m_activeAction;
    const QString itemId = m_activeItemId;
    const bool wasMutating = m_activeMutating;
    m_jobRunning = false;
    m_busy = false;
    m_refreshing = false;
    if (wasMutating) {
        setScreenAwake(false);
    }

    if (action == "email-status") {
        applyEmailStatusResult(ok, jsonLine, errorText);
        dispatchPendingJob();
        return;
    }
    if (action == "email-add") {
        applyEmailAddResult(ok, jsonLine, errorText);
        dispatchPendingJob();
        return;
    }
    if (action.startsWith("font-")) {
        applyFontResult(action, ok, jsonLine, errorText);
        dispatchPendingJob();
        return;
    }
    if (action.startsWith("bar-")) {
        applyBarResult(action, ok, jsonLine, errorText);
        dispatchPendingJob();
        return;
    }
    if (action == "open") {
        if (!ok) {
            show(m_statusText, errorText.isEmpty() ? zh("无法打开该应用，请从主屏幕启动") : errorText);
        } else {
            bb::data::JsonDataAccess parser;
            const QVariantMap map = parser.loadFromBuffer(jsonLine).toMap();
            if (!map.value("ok").toBool()) {
                show(m_statusText, zh("无法拉起该应用，请从主屏幕打开"));
            } else {
                emit changed();
            }
        }
        dispatchPendingJob();
        return;
    }

    if (!ok) {
        show(zh("操作未完成"), errorText);
        if (action == "install-all" || ((action == "install" || action == "reinstall") && itemId == "voice")) {
            emit voiceServiceUpdated();
            if (itemId == "voice" && !errorText.isEmpty()) {
                emit toastMessage(errorText);
            }
        }
        dispatchPendingJob();
        return;
    }

    bb::data::JsonDataAccess parser;
    const QVariantMap map = parser.loadFromBuffer(jsonLine).toMap();
    if (parser.hasError() || map.isEmpty()) {
        show(zh("工具箱未返回有效结果"), zh("请刷新状态后重试"));
        if (action == "install-all" || ((action == "install" || action == "reinstall") && itemId == "voice")) {
            emit voiceServiceUpdated();
        }
        dispatchPendingJob();
        return;
    }

    applyItemsResult(map, jsonLine, false);
    if (map.value("ok").toBool()) {
        saveStatusCache(jsonLine);
    }
    if (action == "install-all" || ((action == "install" || action == "reinstall") && itemId == "voice")) {
        emit voiceServiceUpdated();
        if (!map.value("ok").toBool() && itemId == "voice") {
            const QString err = map.value("error").toString();
            emit toastMessage(err.isEmpty() ? zh("语音服务重启失败") : err);
        }
    }
    dispatchPendingJob();
}

void ToolsController::dispatchPendingJob()
{
    if (!m_hasPendingJob || m_jobRunning) return;
    const QString action = m_pendingAction;
    const QString itemId = m_pendingItemId;
    const int timeoutMs = m_pendingTimeoutMs;
    const bool mutating = m_pendingMutating;
    const bool silent = m_pendingSilent;
    const QByteArray payload = m_pendingPayload;
    m_hasPendingJob = false;
    m_pendingAction.clear();
    m_pendingItemId.clear();
    m_pendingMutating = false;
    m_pendingSilent = false;
    m_pendingPayload.clear();
    submitJob(action, itemId, timeoutMs, mutating, false, payload, silent);
}

void ToolsController::updateRowsInPlace(const QVariantList &newRows)
{
    if (m_items->size() == newRows.size()) {
        for (int i = 0; i < newRows.size(); ++i) {
            if (m_items->value(i) != newRows.at(i)) {
                m_items->replace(i, newRows.at(i));
            }
        }
        return;
    }
    m_items->clear();
    for (int i = 0; i < newRows.size(); ++i) {
        m_items->append(newRows.at(i));
    }
}

void ToolsController::applyItemsResult(const QVariantMap &map, const QByteArray &rawLine, bool fromCache)
{
    Q_UNUSED(rawLine);
    const QVariantList items = map.value("items").toList();
    QVariantList newRows;
    int readyCount = 0;
    bool canInstall = false;
    bool seenSystem = false;
    bool seenApp = false;

    for (int i = 0; i < items.size(); ++i) {
        QVariantMap row = items.at(i).toMap();
        const QString section = row.value("section").toString();
        const QString kind = row.value("kind").toString();
        const QString state = row.value("state").toString();
        const bool isReady = (state == "installed" || state == "newer_on_phone" || state == "ready");
        if (isReady) readyCount++;
        if (kind != "tool" && (state == "absent" || state == "upgrade")
                && (row.value("bundled").toBool() || row.value("external_ready").toBool())) {
            canInstall = true;
        }

        if (section == "system" && !seenSystem) {
            QVariantMap h;
            h.insert("row_type", "header");
            h.insert("section_title", zh("内置功能"));
            newRows.append(h);
            seenSystem = true;
        } else if (section == "app" && !seenApp) {
            QVariantMap h;
            h.insert("row_type", "header");
            h.insert("section_title", zh("扩展应用"));
            newRows.append(h);
            seenApp = true;
        }

        QString badge;
        if (state == "ready") {
            badge = zh("可用");
        } else if (state == "installed" || state == "newer_on_phone") {
            badge = (section == "system") ? zh("已启用") : zh("已安装");
        } else if (state == "upgrade") {
            badge = zh("可更新");
        } else if (state == "unavailable") {
            badge = zh("缺原装");
        } else {
            badge = (section == "system") ? zh("未启用") : zh("未安装");
        }

        row.insert("row_type", "item");
        row.insert("status_badge", badge);
        row.insert("is_ready", isReady);
        row.insert("is_primary_cta", !isReady && state != "unavailable");
        row.insert("display_detail", row.value("detail").toString());
        newRows.append(row);
    }

    if (!newRows.isEmpty()) updateRowsInPlace(newRows);

    if (map.contains("email_accounts") && map.value("email_accounts").type() == QVariant::List) {
        formatEmailAccounts(map.value("email_accounts").toList());
        m_emailLoaded = true;
        emit emailChanged();
    }
    if (map.contains("font_summary") && map.value("font_summary").type() == QVariant::Map) {
        applyFontSummary(map.value("font_summary").toMap());
        emit fontChanged();
    }

    if (!items.isEmpty()) {
        m_allReady = readyCount == items.size();
        m_canInstallAll = canInstall;
        m_readySummary = QString("%1/%2 ").arg(readyCount).arg(items.size()) + zh("就绪");
    }

    if (fromCache) {
        m_statusText = m_allReady
            ? zh("全部功能已就绪，点击任意项即可使用")
            : zh("常用的内置即用，大的按需安装");
        m_notice = "";
        emit changed();
        return;
    }

    const QString error = map.value("error").toString();
    const QString rootRebootHint = map.value("root_bridge_needs_reboot").toBool()
        ? zh("已自动修复开机 Root 兼容脚本；本次开机 /bin/__root 仍受旧脚本影响，重启一次手机后旧版 VoLTE 等应用即可恢复识别 Root。")
        : QString();
    if (map.value("ok").toBool()) {
        if (m_activeAction == "inspect") {
            show(m_allReady
                 ? zh("全部功能已就绪，点击任意项打开或设置")
                 : (m_canInstallAll
                    ? zh("还有 ") + QString::number(items.size() - readyCount) + zh(" 项待启用或安装，点击对应卡片或点底部一键安装")
                    : zh("所有内置功能已就绪，外部扩展包按需安装")),
                 rootRebootHint);
            consumeOpenRequest();
            consumePageRequest();
        } else if (m_activeAction == "install-all" && map.contains("installed_count") && map.value("installed_count").toInt() == 0) {
            show(m_allReady
                 ? zh("全部功能已就绪，点击任意项即可使用")
                 : zh("当前所有可用项均已就绪"),
                 rootRebootHint);
            emit toastMessage(zh("当前可用项均已就绪"));
        } else {
            show(m_allReady
                 ? zh("安装完成，全部功能已就绪")
                 : zh("安装已完成，状态已更新"),
                 rootRebootHint);
            emit toastMessage(zh("已完成安装并更新状态"));
        }
    } else if (m_activeAction == "install-all" && map.value("installed_count").toInt() > 0) {
        const int done = map.value("installed_count").toInt();
        show(zh("已完成 ") + QString::number(done) + zh(" 项，部分项未完成"), error);
        emit toastMessage(zh("部分项目安装未完成，请查看顶部提示"));
    } else if (error == "package_not_staged") {
        show(zh("未找到 BB-Chromium 安装包"), zh("请将 bb10-browser.bar 放入手机 downloads 目录后再试"));
    } else if (error == "package_hash_mismatch") {
        show(zh("安装包校验不一致"), zh("请重新下载与当前版本匹配的 bb10-browser.bar"));
    } else if (error == "root_required") {
        show(zh("Root 权限尚未就绪"), zh("请等开机 Root 成功提示后再试"));
    } else if (error == "open_unavailable" || error == "not_installed") {
        show(m_statusText, zh("请从主屏幕打开该应用"));
    } else {
        show(zh("操作未能完成"), error.isEmpty() ? zh("请刷新状态后重试") : error);
    }
}

void ToolsController::formatEmailAccounts(const QVariantList &accounts)
{
    if (accounts.isEmpty()) {
        m_emailStatusText = zh("还没有添加系统邮箱");
        m_emailAccountsText = "";
        return;
    }
    m_emailStatusText = zh("已添加 ") + QString::number(accounts.size()) + zh(" 个系统 Hub 邮箱");
    QStringList lines;
    for (int i = 0; i < accounts.size(); ++i) {
        const QVariantMap acc = accounts.at(i).toMap();
        const QString name = acc.value("name").toString().trimmed();
        const QString email = acc.value("email_address").toString().trimmed();
        const QString server = acc.value("server").toString().trimmed();
        const bool sameLabel = name.isEmpty() || name.compare(email, Qt::CaseInsensitive) == 0;
        QString entry = QString("%1. ").arg(i + 1) + (sameLabel ? email : (name + zh(" · ") + email));
        if (!server.isEmpty()) {
            entry += " (" + server + ")";
        }
        lines << entry;
    }
    m_emailAccountsText = lines.join("\n");
}

void ToolsController::updateEmailRowSummary(int accountCount)
{
    const int count = m_items->size();
    for (int i = 0; i < count; ++i) {
        QVariantMap row = m_items->value(i).toMap();
        if (row.value("id").toString() != "email") continue;
        if (accountCount > 0) {
            row.insert("display_detail",
                       zh("已添加 ") + QString::number(accountCount) + zh(" 个 Hub 邮箱，点此查看或添加"));
            row.insert("action_label", zh("管理"));
        } else {
            row.insert("display_detail", zh("一键把 QQ / 163 等邮箱添加到系统 Hub"));
            row.insert("action_label", zh("添加"));
        }
        m_items->replace(i, row);
        break;
    }
}

void ToolsController::clearEmailNotice()
{
    if (!m_emailNotice.isEmpty()) {
        m_emailNotice.clear();
        emit emailChanged();
    }
}

void ToolsController::refreshEmail()
{
    submitJob("email-status", QString(), 45000, false, false);
}

void ToolsController::applyEmailStatusResult(bool ok, const QByteArray &line, const QString &err)
{
    if (!ok) {
        m_emailStatusText = zh("暂时无法读取系统邮箱");
        m_emailNotice = err;
        emit changed();
        emit emailChanged();
        return;
    }
    bb::data::JsonDataAccess json;
    const QVariantMap map = json.loadFromBuffer(line).toMap();
    if (json.hasError() || !map.value("ok").toBool()) {
        m_emailStatusText = zh("暂时无法读取系统邮箱");
        m_emailNotice = map.value("error").toString();
        emit changed();
        emit emailChanged();
        return;
    }
    const QVariantList accounts = map.value("accounts").toList();
    formatEmailAccounts(accounts);
    m_emailLoaded = true;
    m_emailNotice = "";
    updateEmailRowSummary(accounts.size());
    emit changed();
    emit emailChanged();
}

void ToolsController::addEmail(int presetIndex, int protocolIndex,
                               const QString &email, const QString &password,
                               const QString &yourName,
                               const QString &incomingServer,
                               const QString &smtpServer)
{
    if (m_busy) return;
    QString trimmedEmail = email.trimmed();
    trimmedEmail.replace(QChar(0xFF20), QChar('@'));
    const QString trimmedPass = password.trimmed();
    if (trimmedEmail.isEmpty() || !trimmedEmail.contains("@")) {
        m_emailNotice = zh("请先填写正确的邮箱地址，例如 you@qq.com");
        emit emailChanged();
        return;
    }
    if (trimmedPass.isEmpty()) {
        m_emailNotice = zh("请填写网页邮箱生成的授权码或密码");
        emit emailChanged();
        return;
    }
    const int presetCount = int(sizeof(kEmailPresets) / sizeof(kEmailPresets[0]));
    int pIdx = presetIndex;
    if (pIdx < 0 || pIdx >= presetCount) pIdx = 0;
    const QString preset = QString::fromLatin1(kEmailPresets[pIdx]);
    const QString protocol = (protocolIndex == 1) ? QString("pop") : QString("imap");

    QVariantMap req;
    req.insert("preset", preset);
    req.insert("protocol", protocol);
    req.insert("email", trimmedEmail);
    req.insert("password", trimmedPass);
    req.insert("your_name", yourName.trimmed());
    req.insert("incoming_server", incomingServer.trimmed());
    req.insert("smtp_server", smtpServer.trimmed());

    QByteArray payload;
    bb::data::JsonDataAccess writer;
    writer.saveToBuffer(req, &payload);
    if (writer.hasError() || payload.isEmpty()) {
        m_emailNotice = zh("无法生成邮箱配置，请重试");
        emit emailChanged();
        return;
    }

    submitJob("email-add", QString(), 90000, true, false, payload);
}

void ToolsController::applyEmailAddResult(bool ok, const QByteArray &line, const QString &err)
{
    if (!ok) {
        m_emailNotice = err;
        emit changed();
        emit emailChanged();
        return;
    }
    bb::data::JsonDataAccess parser;
    const QVariantMap map = parser.loadFromBuffer(line).toMap();
    if (parser.hasError() || map.isEmpty()) {
        m_emailNotice = zh("系统邮箱服务未返回有效结果，请重试");
        emit changed();
        emit emailChanged();
        return;
    }
    if (map.contains("accounts") && map.value("accounts").type() == QVariant::List) {
        const QVariantList accounts = map.value("accounts").toList();
        formatEmailAccounts(accounts);
        m_emailLoaded = true;
        updateEmailRowSummary(accounts.size());
    }
    if (map.value("ok").toBool()) {
        m_emailNotice = map.value("message").toString();
        const bool created = map.value("created").toBool();
        const bool alreadyExists = map.value("already_exists").toBool();
        if (created) {
            emit emailAdded();
            emit toastMessage(zh("邮箱已添加到系统 Hub"));
        } else if (alreadyExists) {
            emit emailAdded();
            emit toastMessage(zh("该邮箱已在系统账户中"));
        } else {
            emit emailAdded();
        }
    } else {
        m_emailNotice = map.value("error").toString();
    }
    emit changed();
    emit emailChanged();
}

void ToolsController::applyFontSummary(const QVariantMap &summary)
{
    m_fontActive = summary.value("active").toBool();
    m_fontBootEnabled = summary.value("boot_enabled").toBool();
    m_fontCanRestore = summary.value("can_restore").toBool() || m_fontActive;
    if (!m_fontActive) {
        m_fontStatusText = zh("当前使用系统原厂黑体");
        m_fontDetailText = m_fontCanRestore
            ? zh("检测到残留自定义字体文件或开机挂载，可点下方“一键还原”彻底清理")
            : zh("原厂中文黑体 (Monotype Hei GB18030)，无自定义字体挂载");
        return;
    }
    const QString regName = summary.value("regular_name").toString();
    const QString boldName = summary.value("bold_name").toString();
    const bool separateBold = summary.value("separate_bold").toBool();
    m_fontStatusText = zh("当前已启用：") + (regName.isEmpty() ? zh("自定义字体") : regName);
    QStringList parts;
    if (separateBold && !boldName.isEmpty()) {
        parts << (zh("常规：") + regName + zh(" · 粗体：") + boldName);
    } else {
        parts << zh("常规与粗体中文均已覆盖");
    }
    parts << (m_fontBootEnabled ? zh("开机自动保持") : zh("仅本次开机生效"));
    m_fontDetailText = parts.join(zh(" · "));
}

void ToolsController::updateFontRowSummary(const QVariantMap &summary)
{
    const int count = m_items->size();
    const bool active = summary.value("active").toBool();
    const QString regName = summary.value("regular_name").toString();
    for (int i = 0; i < count; ++i) {
        QVariantMap row = m_items->value(i).toMap();
        if (row.value("id").toString() != "font") continue;
        if (active) {
            row.insert("display_detail",
                       zh("已启用「") + (regName.isEmpty() ? zh("自定义字体") : regName) + zh("」，点此切换或还原"));
            row.insert("action_label", zh("管理"));
        } else {
            row.insert("display_detail", zh("替换系统中文为自定义 TrueType (.ttf) 字体"));
            row.insert("action_label", zh("设置"));
        }
        m_items->replace(i, row);
        break;
    }
}

void ToolsController::refreshFont()
{
    submitJob("font-status", QString(), 30000, false, false);
}

void ToolsController::pickFontFile(bool isBold)
{
    if (m_busy) return;
    if (m_fontPicker) {
        m_fontPicker->deleteLater();
        m_fontPicker = 0;
    }
    m_fontPickIsBold = isBold;
    m_fontPicker = new bb::cascades::pickers::FilePicker(this);
    m_fontPicker->setType(bb::cascades::pickers::FileType::Other);
    m_fontPicker->setMode(bb::cascades::pickers::FilePickerMode::Picker);
    m_fontPicker->setTitle(isBold ? zh("选择粗体字体 (.ttf)") : zh("选择常规字体 (.ttf)"));
    m_fontPicker->setFilter(QStringList() << "*.ttf" << "*.TTF");
    QStringList dirs;
    if (QDir("/accounts/1000/shared/downloads").exists()) {
        dirs << "/accounts/1000/shared/downloads";
    }
    if (QDir("/accounts/1000/shared").exists()) {
        dirs << "/accounts/1000/shared";
    }
    if (QDir("/accounts/1000/removable/sdcard").exists()) {
        dirs << "/accounts/1000/removable/sdcard";
    }
    if (dirs.isEmpty()) {
        dirs << "/accounts/1000/shared";
    }
    m_fontPicker->setDirectories(dirs);
    connect(m_fontPicker, SIGNAL(fileSelected(const QStringList&)),
            this, SLOT(onFontFileSelected(const QStringList&)));
    connect(m_fontPicker, SIGNAL(canceled()),
            this, SLOT(onFontPickerCanceled()));
    m_fontPicker->open();
}

void ToolsController::onFontFileSelected(const QStringList &selectedFiles)
{
    if (!selectedFiles.isEmpty()) {
        const QString chosen = selectedFiles.first().trimmed();
        if (!chosen.isEmpty()) {
            if (m_fontPickIsBold) {
                m_fontBoldPath = chosen;
            } else {
                m_fontRegularPath = chosen;
            }
            m_fontNotice = "";
            emit fontChanged();
        }
    }
    if (m_fontPicker) {
        m_fontPicker->deleteLater();
        m_fontPicker = 0;
    }
}

void ToolsController::onFontPickerCanceled()
{
    if (m_fontPicker) {
        m_fontPicker->deleteLater();
        m_fontPicker = 0;
    }
}

static QString shortBarPath(const QString &path)
{
    if (path.startsWith("/accounts/1000/shared/")) return path.mid(22);
    if (path.startsWith("/accounts/1000/removable/")) return path.mid(25);
    return path;
}

static QString formatBarSize(qint64 size)
{
    if (size >= 1024 * 1024) {
        return QString::number(size / (1024.0 * 1024.0), 'f', 1) + zh(" MB");
    }
    if (size <= 0) return zh("0 KB");
    const qint64 kb = qMax(qint64(1), (size + 1023) / 1024);
    return QString::number(kb) + zh(" KB");
}

static QString barStatusLabel(const QString &state)
{
    if (state == "installed") return zh("已安装");
    if (state == "system") return zh("系统包");
    if (state == "invalid") return zh("无法读取");
    return zh("未安装");
}

static QVariantMap decorateBarRow(const QVariantMap &source)
{
    QVariantMap row = source;
    row.insert("row_type", "item");
    const QString path = row.value("path").toString();
    row.insert("status_label", barStatusLabel(row.value("status").toString()));
    row.insert("short_path", shortBarPath(path));
    return row;
}

void ToolsController::applyBarSelection(const QVariantMap &row)
{
    if (row.isEmpty()) {
        m_barName.clear();
        m_barPackage.clear();
        m_barVersion.clear();
        m_barInstalledVersion.clear();
        m_barSizeText.clear();
        m_barPathText.clear();
        m_barState.clear();
        m_barReason.clear();
        m_barSelectedPath.clear();
        m_barCanInstall = false;
        m_barCanOpen = false;
        emit barChanged();
        return;
    }
    m_barSelectedPath = row.value("path").toString();
    m_barName = row.value("name").toString();
    m_barPackage = row.value("package_name").toString();
    m_barVersion = row.value("version").toString();
    m_barInstalledVersion = row.value("installed_version").toString();
    m_barSizeText = formatBarSize(row.value("size").toLongLong());
    m_barPathText = shortBarPath(m_barSelectedPath);
    m_barState = row.value("status").toString();
    m_barReason = row.value("reason").toString();
    m_barCanInstall = (m_barState == "absent" || m_barState == "installed");
    m_barCanOpen = (m_barState == "installed");
    emit barChanged();
}

void ToolsController::applyBarResult(const QString &action, bool ok, const QByteArray &line, const QString &err)
{
    if (!ok) {
        m_barNotice = err.isEmpty() ? zh("操作未完成") : err;
        m_barLoaded = true;
        emit barChanged();
        return;
    }
    bb::data::JsonDataAccess parser;
    const QVariantMap map = parser.loadFromBuffer(line).toMap();
    if (parser.hasError() || map.isEmpty()) {
        m_barNotice = zh("工具箱未返回有效结果");
        emit barChanged();
        return;
    }
    if (!map.value("ok").toBool()) {
        const QString message = map.value("error").toString();
        m_barNotice = message.isEmpty() ? zh("操作未完成") : message;
        m_barLoaded = true;
        emit barChanged();
        return;
    }
    if (action == "bar-open") {
        m_barNotice = zh("正在打开 ") + m_barName;
        emit toastMessage(m_barNotice);
        emit barChanged();
        return;
    }
    if (action == "bar-install") {
        const QVariantMap candidate = decorateBarRow(map.value("candidate").toMap());
        const QString path = candidate.value("path").toString();
        bool replaced = false;
        if (!path.isEmpty()) {
            for (int i = 0; i < m_barItems->size(); ++i) {
                if (m_barItems->value(i).toMap().value("path").toString() == path) {
                    m_barItems->replace(i, candidate);
                    replaced = true;
                    break;
                }
            }
        }
        m_barNotice = zh("安装完成。");
        m_barLoaded = true;
        if (!candidate.isEmpty()) applyBarSelection(candidate);
        Q_UNUSED(replaced);
        emit toastMessage(zh("安装完成"));
        emit barChanged();
        return;
    }

    const QVariantList candidates = map.value("candidates").toList();
    m_barItems->clear();
    QVariantMap preferRow;
    QVariantMap previousRow;
    QVariantMap firstRow;
    for (int i = 0; i < candidates.size(); ++i) {
        const QVariantMap row = decorateBarRow(candidates.at(i).toMap());
        m_barItems->append(row);
        if (firstRow.isEmpty()) firstRow = row;
        if (!m_barPreferName.isEmpty() && row.value("filename").toString() == m_barPreferName) {
            preferRow = row;
        }
        if (!m_barSelectedPath.isEmpty() && row.value("path").toString() == m_barSelectedPath) {
            previousRow = row;
        }
    }
    m_barPreferName.clear();
    QStringList notes;
    const QString message = map.value("message").toString();
    if (!message.isEmpty()) notes << message;
    if (map.value("truncated").toBool()) notes << zh("只显示前 40 个。");
    if (notes.isEmpty()) {
        if (candidates.isEmpty()) m_barStatusText = zh("未发现 .bar，可点浏览文件选择。");
        else m_barStatusText = zh("找到 ") + QString::number(candidates.size()) + zh(" 个 BAR。");
    } else {
        m_barStatusText = notes.join(zh(" "));
    }
    m_barNotice = "";
    m_barLoaded = true;
    if (!preferRow.isEmpty()) applyBarSelection(preferRow);
    else if (!previousRow.isEmpty()) applyBarSelection(previousRow);
    else if (!firstRow.isEmpty()) applyBarSelection(firstRow);
    else applyBarSelection(QVariantMap());
}

void ToolsController::refreshBar()
{
    const QByteArray payload = m_barExtraPayload;
    m_barExtraPayload.clear();
    submitJob("bar-status", QString(), 30000, false, false, payload, false);
}

void ToolsController::pickBarFile()
{
    if (m_busy) return;
    if (m_barPicker) {
        m_barPicker->deleteLater();
        m_barPicker = 0;
    }
    m_barPicker = new bb::cascades::pickers::FilePicker(this);
    m_barPicker->setType(bb::cascades::pickers::FileType::Other);
    m_barPicker->setMode(bb::cascades::pickers::FilePickerMode::Picker);
    m_barPicker->setTitle(zh("选择 BAR 安装包"));
    m_barPicker->setFilter(QStringList() << "*.bar" << "*.BAR");
    QStringList dirs;
    if (QDir("/accounts/1000/shared/downloads").exists()) {
        dirs << "/accounts/1000/shared/downloads";
    }
    if (QDir("/accounts/1000/shared").exists()) {
        dirs << "/accounts/1000/shared";
    }
    if (QDir("/accounts/1000/removable/sdcard").exists()) {
        dirs << "/accounts/1000/removable/sdcard";
    }
    if (dirs.isEmpty()) {
        dirs << "/accounts/1000/shared";
    }
    m_barPicker->setDirectories(dirs);
    connect(m_barPicker, SIGNAL(fileSelected(const QStringList&)),
            this, SLOT(onBarFileSelected(const QStringList&)));
    connect(m_barPicker, SIGNAL(canceled()),
            this, SLOT(onBarPickerCanceled()));
    m_barPicker->open();
}

void ToolsController::onBarFileSelected(const QStringList &selectedFiles)
{
    if (m_barPicker) {
        m_barPicker->deleteLater();
        m_barPicker = 0;
    }
    if (selectedFiles.isEmpty()) return;
    const QString chosen = selectedFiles.first().trimmed();
    if (chosen.isEmpty()) return;
    int slash = qMax(chosen.lastIndexOf('/'), chosen.lastIndexOf('\\'));
    m_barPreferName = slash >= 0 ? chosen.mid(slash + 1) : chosen;
    m_barExtraPayload = chosen.toUtf8();
    if (!m_barExtraPayload.endsWith('\n')) m_barExtraPayload.append('\n');
    refreshBar();
}

void ToolsController::onBarPickerCanceled()
{
    if (m_barPicker) {
        m_barPicker->deleteLater();
        m_barPicker = 0;
    }
}

void ToolsController::selectBar(const QVariantList &indexPath)
{
    if (indexPath.isEmpty()) return;
    const QVariantMap row = m_barItems->data(indexPath).toMap();
    if (row.value("row_type").toString() != "item") return;
    applyBarSelection(row);
}

void ToolsController::installSelectedBar()
{
    if (m_busy || !m_barCanInstall || m_barSelectedPath.isEmpty()) return;
    QByteArray payload = m_barSelectedPath.toUtf8();
    if (!payload.endsWith('\n')) payload.append('\n');
    submitJob("bar-install", QString(), 360000, true, false, payload, false);
}

void ToolsController::openSelectedBar()
{
    if (m_busy || !m_barCanOpen || m_barPackage.isEmpty()) return;
    submitJob("bar-open", m_barPackage, 20000, false, false, QByteArray(), false);
}

void ToolsController::setFontRegularPath(const QString &path)
{
    const QString trimmed = path.trimmed();
    if (m_fontRegularPath == trimmed) return;
    m_fontRegularPath = trimmed;
    m_fontNotice = "";
    emit fontChanged();
}

void ToolsController::setFontBoldPath(const QString &path)
{
    const QString trimmed = path.trimmed();
    if (m_fontBoldPath == trimmed) return;
    m_fontBoldPath = trimmed;
    m_fontNotice = "";
    emit fontChanged();
}

void ToolsController::applyFont(bool useSeparateBold)
{
    if (m_busy) return;
    const QString reg = m_fontRegularPath.trimmed();
    const QString bold = useSeparateBold ? m_fontBoldPath.trimmed() : QString();
    if (reg.isEmpty()) {
        m_fontNotice = zh("请先选择常规 TrueType (.ttf) 字体文件");
        emit fontChanged();
        return;
    }
    if (useSeparateBold && bold.isEmpty()) {
        m_fontNotice = zh("已勾选单独粗体，请先选择粗体 .ttf 文件或取消勾选");
        emit fontChanged();
        return;
    }
    QVariantMap req;
    req.insert("regular_path", reg);
    req.insert("bold_path", bold);

    QByteArray payload;
    bb::data::JsonDataAccess writer;
    writer.saveToBuffer(req, &payload);
    if (writer.hasError() || payload.isEmpty()) {
        m_fontNotice = zh("无法生成字体配置，请重试");
        emit fontChanged();
        return;
    }
    submitJob("font-apply", QString(), 120000, true, false, payload);
}

void ToolsController::restoreFont()
{
    if (m_busy) return;
    submitJob("font-restore", QString(), 60000, true, false);
}

void ToolsController::restartFontApps()
{
    if (m_busy) return;
    submitJob("font-restart-apps", QString(), 90000, true, false);
}

void ToolsController::applyFontResult(const QString &action, bool ok,
                                      const QByteArray &line, const QString &err)
{
    if (!ok) {
        if (action == "font-status" && !m_fontLoaded) {
            m_fontStatusText = zh("暂时无法读取系统字体状态");
        }
        m_fontNotice = err;
        emit changed();
        emit fontChanged();
        return;
    }
    bb::data::JsonDataAccess parser;
    const QVariantMap map = parser.loadFromBuffer(line).toMap();
    if (parser.hasError() || map.isEmpty()) {
        m_fontNotice = zh("系统字体服务未返回有效结果，请重试");
        emit changed();
        emit fontChanged();
        return;
    }
    if (map.contains("summary") && map.value("summary").type() == QVariant::Map) {
        const QVariantMap summary = map.value("summary").toMap();
        applyFontSummary(summary);
        updateFontRowSummary(summary);
    }
    if (map.contains("candidates") && map.value("candidates").type() == QVariant::List) {
        m_fontCandidates = map.value("candidates").toList();
        if (m_fontRegularPath.isEmpty() && !m_fontCandidates.isEmpty()) {
            m_fontRegularPath = m_fontCandidates.first().toMap().value("path").toString();
        }
    }
    m_fontLoaded = true;
    if (map.value("ok").toBool()) {
        m_fontNotice = map.value("message").toString();
        if (action == "font-apply") {
            emit toastMessage(zh("系统字体已应用，请点“重启应用”立即生效"));
        } else if (action == "font-restore") {
            emit toastMessage(zh("已还原系统原厂黑体"));
        } else if (action == "font-restart-apps") {
            emit toastMessage(zh("已重启相关应用，可立即查看字体效果"));
        }
    } else {
        m_fontNotice = map.value("error").toString();
    }
    emit changed();
    emit fontChanged();
}

void ToolsController::consumeOpenRequest()
{
    const QString path = QString::fromLatin1(kSharedDir) + "/open-request";
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) return;
    const QString id = QString::fromUtf8(file.readAll()).trimmed();
    file.close();
    if (id.isEmpty() || id.contains(QRegExp("[^a-z-]"))) {
        QFile::remove(path);
        return;
    }
    const int count = m_items->size();
    for (int i = 0; i < count; ++i) {
        const QVariantMap item = m_items->value(i).toMap();
        if (item.value("id").toString() != id) continue;
        QFile::remove(path);
        const QString state = item.value("state").toString();
        const QString target = item.value("invoke").toString();
        if ((state == "installed" || state == "newer_on_phone") && !target.isEmpty()) {
            invokeAppTarget(id, item.value("title").toString(), target);
        }
        return;
    }
}

void ToolsController::consumePageRequest()
{
    const QString path = QString::fromLatin1(kSharedDir) + "/page-request";
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) return;
    const QString page = QString::fromUtf8(file.readAll()).trimmed();
    file.close();
    QFile::remove(path);
    if (page == "voice") {
        trace("page-open voice");
        emit openVoicePage();
    } else if (page == "email") {
        trace("page-open email");
        emit openEmailPage();
    } else if (page == "font") {
        trace("page-open font");
        emit openFontPage();
    } else if (page == "about") {
        trace("page-open about");
        emit openAboutPage();
    }
}
