#ifndef OCTOBBTOOLS_TOOLS_CONTROLLER_H
#define OCTOBBTOOLS_TOOLS_CONTROLLER_H

#include <bb/cascades/ArrayDataModel>
#include <bb/cascades/pickers/FilePicker>
#include <bb/system/InvokeManager>
#include <QByteArray>
#include <QObject>
#include <QProcess>
#include <QString>
#include <QStringList>
#include <QTimer>
#include <QVariantList>
#include <QVariantMap>

class I18n;

class ToolListModel : public bb::cascades::ArrayDataModel {
    Q_OBJECT
public:
    explicit ToolListModel(QObject *parent = 0)
        : bb::cascades::ArrayDataModel(parent) {}

    Q_INVOKABLE virtual QString itemType(const QVariantList &indexPath) {
        if (indexPath.isEmpty()) return QString();
        return data(indexPath).toMap().value("row_type").toString();
    }
};

class ToolsController : public QObject {
    Q_OBJECT
    Q_PROPERTY(bb::cascades::DataModel *items READ items CONSTANT)
    Q_PROPERTY(QString appVersion READ appVersion CONSTANT)
    Q_PROPERTY(QString statusText READ statusText NOTIFY changed)
    Q_PROPERTY(QString notice READ notice NOTIFY changed)
    Q_PROPERTY(QString readySummary READ readySummary NOTIFY changed)
    Q_PROPERTY(bool allReady READ allReady NOTIFY changed)
    Q_PROPERTY(bool canInstallAll READ canInstallAll NOTIFY changed)
    Q_PROPERTY(bool busy READ busy NOTIFY changed)
    Q_PROPERTY(bool refreshing READ refreshing NOTIFY changed)
    Q_PROPERTY(QString activeAction READ activeAction NOTIFY changed)
    Q_PROPERTY(QString activeItemId READ activeItemId NOTIFY changed)
    Q_PROPERTY(bool working READ working NOTIFY changed)
    Q_PROPERTY(QString emailStatusText READ emailStatusText NOTIFY emailChanged)
    Q_PROPERTY(QString emailAccountsText READ emailAccountsText NOTIFY emailChanged)
    Q_PROPERTY(QString emailNotice READ emailNotice NOTIFY emailChanged)
    Q_PROPERTY(bool emailLoaded READ emailLoaded NOTIFY emailChanged)
    Q_PROPERTY(bool fontActive READ fontActive NOTIFY fontChanged)
    Q_PROPERTY(bool fontCanRestore READ fontCanRestore NOTIFY fontChanged)
    Q_PROPERTY(bool fontBootEnabled READ fontBootEnabled NOTIFY fontChanged)
    Q_PROPERTY(bool fontLoaded READ fontLoaded NOTIFY fontChanged)
    Q_PROPERTY(QString fontStatusText READ fontStatusText NOTIFY fontChanged)
    Q_PROPERTY(QString fontDetailText READ fontDetailText NOTIFY fontChanged)
    Q_PROPERTY(QString fontNotice READ fontNotice NOTIFY fontChanged)
    Q_PROPERTY(QVariantList fontCandidates READ fontCandidates NOTIFY fontChanged)
    Q_PROPERTY(QString fontRegularPath READ fontRegularPath NOTIFY fontChanged)
    Q_PROPERTY(QString fontBoldPath READ fontBoldPath NOTIFY fontChanged)
    Q_PROPERTY(bb::cascades::DataModel *barItems READ barItems CONSTANT)
    Q_PROPERTY(QString barStatusText READ barStatusText NOTIFY barChanged)
    Q_PROPERTY(QString barNotice READ barNotice NOTIFY barChanged)
    Q_PROPERTY(QString barName READ barName NOTIFY barChanged)
    Q_PROPERTY(QString barPackage READ barPackage NOTIFY barChanged)
    Q_PROPERTY(QString barVersion READ barVersion NOTIFY barChanged)
    Q_PROPERTY(QString barInstalledVersion READ barInstalledVersion NOTIFY barChanged)
    Q_PROPERTY(QString barSizeText READ barSizeText NOTIFY barChanged)
    Q_PROPERTY(QString barPathText READ barPathText NOTIFY barChanged)
    Q_PROPERTY(QString barState READ barState NOTIFY barChanged)
    Q_PROPERTY(QString barReason READ barReason NOTIFY barChanged)
    Q_PROPERTY(QString barSelectedPath READ barSelectedPath NOTIFY barChanged)
    Q_PROPERTY(bool barLoaded READ barLoaded NOTIFY barChanged)
    Q_PROPERTY(bool barCanInstall READ barCanInstall NOTIFY barChanged)
    Q_PROPERTY(bool barCanOpen READ barCanOpen NOTIFY barChanged)

public:
    explicit ToolsController(I18n *i18n = 0, QObject *parent = 0);

    bb::cascades::DataModel *items() const { return m_items; }
    QString appVersion() const { return QString::fromLatin1("1.0.0.25"); }
    QString statusText() const { return m_statusText; }
    QString notice() const { return m_notice; }
    QString readySummary() const { return m_readySummary; }
    bool allReady() const { return m_allReady; }
    bool canInstallAll() const { return m_canInstallAll; }
    bool busy() const { return m_busy; }
    bool refreshing() const { return m_refreshing; }
    QString activeAction() const { return m_jobRunning ? m_activeAction : QString(); }
    QString activeItemId() const {
        if (m_hasPendingJob && (m_pendingAction == "install" || m_pendingAction == "reinstall"))
            return m_pendingItemId;
        if (m_jobRunning && (m_activeAction == "install" || m_activeAction == "reinstall" || m_activeAction == "open"))
            return m_activeItemId;
        return QString();
    }
    bool working() const { return m_busy || m_refreshing; }
    QString emailStatusText() const { return m_emailStatusText; }
    QString emailAccountsText() const { return m_emailAccountsText; }
    QString emailNotice() const { return m_emailNotice; }
    bool emailLoaded() const { return m_emailLoaded; }
    bool fontActive() const { return m_fontActive; }
    bool fontCanRestore() const { return m_fontCanRestore; }
    bool fontBootEnabled() const { return m_fontBootEnabled; }
    bool fontLoaded() const { return m_fontLoaded; }
    QString fontStatusText() const { return m_fontStatusText; }
    QString fontDetailText() const { return m_fontDetailText; }
    QString fontNotice() const { return m_fontNotice; }
    QVariantList fontCandidates() const { return m_fontCandidates; }
    QString fontRegularPath() const { return m_fontRegularPath; }
    QString fontBoldPath() const { return m_fontBoldPath; }
    bb::cascades::DataModel *barItems() const { return m_barItems; }
    QString barStatusText() const { return m_barStatusText; }
    QString barNotice() const { return m_barNotice; }
    QString barName() const { return m_barName; }
    QString barPackage() const { return m_barPackage; }
    QString barVersion() const { return m_barVersion; }
    QString barInstalledVersion() const { return m_barInstalledVersion; }
    QString barSizeText() const { return m_barSizeText; }
    QString barPathText() const { return m_barPathText; }
    QString barState() const { return m_barState; }
    QString barReason() const { return m_barReason; }
    QString barSelectedPath() const { return m_barSelectedPath; }
    bool barLoaded() const { return m_barLoaded; }
    bool barCanInstall() const { return m_barCanInstall; }
    bool barCanOpen() const { return m_barCanOpen; }

    Q_INVOKABLE void initialize();
    Q_INVOKABLE void refresh();
    Q_INVOKABLE void installAll();
    Q_INVOKABLE void activate(const QVariantList &indexPath);
    Q_INVOKABLE void reinstallItem(const QVariantList &indexPath);
    Q_INVOKABLE void openVoice();
    Q_INVOKABLE void openEmail();
    Q_INVOKABLE void openFont();
    Q_INVOKABLE void installVoice();
    Q_INVOKABLE void clearEmailNotice();
    Q_INVOKABLE void refreshEmail();
    Q_INVOKABLE void addEmail(const QString &presetId, int protocolIndex,
                              const QString &email, const QString &password,
                              const QString &yourName,
                              const QString &incomingServer,
                              const QString &smtpServer);
    Q_INVOKABLE void refreshFont();
    Q_INVOKABLE void pickFontFile(bool isBold);
    Q_INVOKABLE void setFontRegularPath(const QString &path);
    Q_INVOKABLE void setFontBoldPath(const QString &path);
    Q_INVOKABLE void applyFont(bool useSeparateBold);
    Q_INVOKABLE void restoreFont();
    Q_INVOKABLE void restartFontApps();
    Q_INVOKABLE void refreshBar();
    Q_INVOKABLE void pickBarFile();
    Q_INVOKABLE void selectBar(const QVariantList &indexPath);
    Q_INVOKABLE void installSelectedBar();
    Q_INVOKABLE void openSelectedBar();

signals:
    void changed();
    void emailChanged();
    void fontChanged();
    void openVoicePage();
    void openEmailPage();
    void openFontPage();
    void openBarPage();
    void openAboutPage();
    void barChanged();
    void voiceServiceUpdated();
    void emailAdded();
    void toastMessage(const QString &text);
    void browserGuideNeeded();

private slots:
    void onProcessStarted();
    void onProcessStdout();
    void onProcessStderr();
    void onProcessFinished(int exitCode, QProcess::ExitStatus exitStatus);
    void onProcessError(QProcess::ProcessError error);
    void onProcessTimeout();
    void onFontFileSelected(const QStringList &selectedFiles);
    void onFontPickerCanceled();
    void onBarFileSelected(const QStringList &selectedFiles);
    void onBarPickerCanceled();
    void onInvokeFinished();
    void onLanguageChanged();

private:
    QString trKey(const char *key) const;
    QString trKeyS(const QString &key) const;
    QString trFormat(const QString &key, const QStringList &args) const;
    QString translateAgentMapMsg(const QVariantMap &map, const char *fallbackField,
                                 const QString &defaultMsg) const;
    QString translatedToolTitle(const QString &id, const QString &fallback) const;
    QString barStatusLabel(const QString &state) const;
    QVariantMap decorateBarRow(const QVariantMap &source) const;
    QString assetPath(const QString &name) const;
    QByteArray readAsset(const QString &name, QString *error) const;
    bool ensureAssetsLoaded(QString *error);
    QByteArray randomBoundary(const QByteArray &avoid1, const QByteArray &avoid2) const;
    void loadInitialRows();
    bool loadStatusCache();
    void saveStatusCache(const QByteArray &jsonLine);
    void invokeAppTarget(const QString &id, const QString &title, const QString &target);
    void submitJob(const QString &action, const QString &itemId, int timeoutMs,
                   bool mutating, bool forceSyncAssets,
                   const QByteArray &reqPayload = QByteArray(),
                   bool silent = false);
    void finishJob(bool ok, const QByteArray &jsonLine, const QString &errorText);
    void applyItemsResult(const QVariantMap &map, const QByteArray &rawLine, bool fromCache);
    void applyEmailStatusResult(bool ok, const QByteArray &line, const QString &err);
    void applyEmailAddResult(bool ok, const QByteArray &line, const QString &err);
    void applyFontSummary(const QVariantMap &summary);
    void applyFontResult(const QString &action, bool ok, const QByteArray &line, const QString &err);
    void applyBarResult(const QString &action, bool ok, const QByteArray &line, const QString &err);
    void applyBarSelection(const QVariantMap &row);
    void updateRowsInPlace(const QVariantList &newRows);
    void formatEmailAccounts(const QVariantList &accounts);
    void updateEmailRowSummary(int accountCount);
    void updateFontRowSummary(const QVariantMap &summary);
    void consumeOpenRequest();
    void consumePageRequest();
    void show(const QString &status, const QString &notice);
    void dispatchPendingJob();

    I18n *m_i18n;
    ToolListModel *m_items;
    ToolListModel *m_barItems;
    bb::system::InvokeManager m_invoke;
    bb::cascades::pickers::FilePicker *m_fontPicker;
    bb::cascades::pickers::FilePicker *m_barPicker;
    bool m_fontPickIsBold;
    QProcess m_process;
    QTimer m_deadline;

    QByteArray m_cachedAgent;
    QByteArray m_cachedCatalog;
    QByteArray m_agentStamp;
    QString m_workingRootBin;
    QStringList m_rootCandidates;
    int m_rootCandidateIdx;
    bool m_agentSynced;
    bool m_retriedMissingAgent;

    QByteArray m_command;
    QByteArray m_stdout;
    QByteArray m_stderr;
    bool m_timedOut;
    bool m_jobRunning;
    QString m_activeAction;
    QString m_activeItemId;
    int m_activeTimeoutMs;
    bool m_activeMutating;
    bool m_activeSilent;
    QByteArray m_activePayload;

    bool m_hasPendingJob;
    QString m_pendingAction;
    QString m_pendingItemId;
    int m_pendingTimeoutMs;
    bool m_pendingMutating;
    bool m_pendingSilent;
    QByteArray m_pendingPayload;

    QString m_statusText;
    QString m_notice;
    QString m_readySummary;
    QString m_emailStatusText;
    QString m_emailAccountsText;
    QString m_emailNotice;
    bool m_emailLoaded;
    bool m_fontActive;
    bool m_fontCanRestore;
    bool m_fontBootEnabled;
    bool m_fontLoaded;
    QString m_fontStatusText;
    QString m_fontDetailText;
    QString m_fontNotice;
    QVariantList m_fontCandidates;
    QString m_fontRegularPath;
    QString m_fontBoldPath;
    QString m_barStatusText;
    QString m_barNotice;
    QString m_barName;
    QString m_barPackage;
    QString m_barVersion;
    QString m_barInstalledVersion;
    QString m_barSizeText;
    QString m_barPathText;
    QString m_barState;
    QString m_barReason;
    QString m_barSelectedPath;
    QString m_barPreferName;
    QByteArray m_barExtraPayload;
    bool m_barLoaded;
    bool m_barCanInstall;
    bool m_barCanOpen;
    QVariantMap m_lastItemsMap;
    bool m_lastItemsFromCache;
    QVariantList m_lastEmailAccounts;
    QVariantMap m_lastFontSummary;
    QVariantList m_lastBarCandidates;
    bool m_lastBarTruncated;
    QString m_lastBarMsg;
    QString m_lastBarMsgCode;

    bool m_allReady;
    bool m_canInstallAll;
    bool m_busy;
    bool m_refreshing;
    bool m_initialized;
};

#endif
