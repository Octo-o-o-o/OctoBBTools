#ifndef OCTOBBTOOLS_TOOLS_CONTROLLER_H
#define OCTOBBTOOLS_TOOLS_CONTROLLER_H

#include <bb/cascades/ArrayDataModel>
#include <bb/system/InvokeManager>
#include <QByteArray>
#include <QObject>
#include <QProcess>
#include <QString>
#include <QTimer>
#include <QVariantList>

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
    Q_PROPERTY(bool busy READ busy NOTIFY changed)
    Q_PROPERTY(bool refreshing READ refreshing NOTIFY changed)
    Q_PROPERTY(bool working READ working NOTIFY changed)
    Q_PROPERTY(QString emailStatusText READ emailStatusText NOTIFY emailChanged)
    Q_PROPERTY(QString emailAccountsText READ emailAccountsText NOTIFY emailChanged)
    Q_PROPERTY(QString emailNotice READ emailNotice NOTIFY emailChanged)
    Q_PROPERTY(bool emailLoaded READ emailLoaded NOTIFY emailChanged)

public:
    explicit ToolsController(QObject *parent = 0);

    bb::cascades::DataModel *items() const { return m_items; }
    QString appVersion() const { return QString::fromLatin1("1.0.0.10"); }
    QString statusText() const { return m_statusText; }
    QString notice() const { return m_notice; }
    QString readySummary() const { return m_readySummary; }
    bool allReady() const { return m_allReady; }
    bool busy() const { return m_busy; }
    bool refreshing() const { return m_refreshing; }
    bool working() const { return m_busy || m_refreshing; }
    QString emailStatusText() const { return m_emailStatusText; }
    QString emailAccountsText() const { return m_emailAccountsText; }
    QString emailNotice() const { return m_emailNotice; }
    bool emailLoaded() const { return m_emailLoaded; }

    Q_INVOKABLE void initialize();
    Q_INVOKABLE void refresh();
    Q_INVOKABLE void installAll();
    Q_INVOKABLE void activate(const QVariantList &indexPath);
    Q_INVOKABLE void reinstallItem(const QVariantList &indexPath);
    Q_INVOKABLE void openVoice();
    Q_INVOKABLE void openEmail();
    Q_INVOKABLE void installVoice();
    Q_INVOKABLE void refreshEmail();
    Q_INVOKABLE void addEmail(int presetIndex, int protocolIndex,
                              const QString &email, const QString &password,
                              const QString &yourName,
                              const QString &incomingServer,
                              const QString &smtpServer);

signals:
    void changed();
    void emailChanged();
    void openVoicePage();
    void openEmailPage();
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

private:
    QString assetPath(const QString &name) const;
    QByteArray readAsset(const QString &name, QString *error) const;
    bool ensureAssetsLoaded(QString *error);
    QByteArray randomBoundary(const QByteArray &avoid1, const QByteArray &avoid2) const;
    void loadInitialRows();
    bool loadStatusCache();
    void saveStatusCache(const QByteArray &jsonLine);
    void submitJob(const QString &action, const QString &itemId, int timeoutMs,
                   bool mutating, bool forceSyncAssets,
                   const QByteArray &emailPayload = QByteArray());
    void finishJob(bool ok, const QByteArray &jsonLine, const QString &errorText);
    void applyItemsResult(const QVariantMap &map, const QByteArray &rawLine, bool fromCache);
    void applyEmailStatusResult(bool ok, const QByteArray &line, const QString &err);
    void applyEmailAddResult(bool ok, const QByteArray &line, const QString &err);
    void updateRowsInPlace(const QVariantList &newRows);
    void formatEmailAccounts(const QVariantList &accounts);
    void updateEmailRowSummary(int accountCount);
    void consumeOpenRequest();
    void consumePageRequest();
    void show(const QString &status, const QString &notice);
    void dispatchPendingJob();

    ToolListModel *m_items;
    bb::system::InvokeManager m_invoke;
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
    QByteArray m_activeEmailPayload;

    bool m_hasPendingJob;
    QString m_pendingAction;
    QString m_pendingItemId;
    int m_pendingTimeoutMs;
    bool m_pendingMutating;
    QByteArray m_pendingEmailPayload;

    QString m_statusText;
    QString m_notice;
    QString m_readySummary;
    QString m_emailStatusText;
    QString m_emailAccountsText;
    QString m_emailNotice;
    bool m_emailLoaded;
    bool m_allReady;
    bool m_busy;
    bool m_refreshing;
    bool m_initialized;
};

#endif
