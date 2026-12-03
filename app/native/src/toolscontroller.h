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

public:
    explicit ToolsController(QObject *parent = 0);

    bb::cascades::DataModel *items() const { return m_items; }
    QString appVersion() const { return QString::fromLatin1("1.0.0.16"); }
    QString statusText() const { return m_statusText; }
    QString notice() const { return m_notice; }
    QString readySummary() const { return m_readySummary; }
    bool allReady() const { return m_allReady; }
    bool canInstallAll() const { return m_canInstallAll; }
    bool busy() const { return m_busy; }
    bool refreshing() const { return m_refreshing; }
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
    Q_INVOKABLE void addEmail(int presetIndex, int protocolIndex,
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

signals:
    void changed();
    void emailChanged();
    void fontChanged();
    void openVoicePage();
    void openEmailPage();
    void openFontPage();
    void openAboutPage();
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
    void onInvokeFinished();

private:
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
    void updateRowsInPlace(const QVariantList &newRows);
    void formatEmailAccounts(const QVariantList &accounts);
    void updateEmailRowSummary(int accountCount);
    void updateFontRowSummary(const QVariantMap &summary);
    void consumeOpenRequest();
    void consumePageRequest();
    void show(const QString &status, const QString &notice);
    void dispatchPendingJob();

    ToolListModel *m_items;
    bb::system::InvokeManager m_invoke;
    bb::cascades::pickers::FilePicker *m_fontPicker;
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
    bool m_allReady;
    bool m_canInstallAll;
    bool m_busy;
    bool m_refreshing;
    bool m_initialized;
};

#endif
