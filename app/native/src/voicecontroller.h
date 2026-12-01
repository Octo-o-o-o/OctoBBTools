#ifndef OCTOBBTOOLS_VOICE_CONTROLLER_H
#define OCTOBBTOOLS_VOICE_CONTROLLER_H

#include <QObject>
#include <QtNetwork/QNetworkAccessManager>
#include <QtNetwork/QNetworkReply>
#include <QtNetwork/QNetworkRequest>
#include <QTimer>
#include <QVariantMap>

class VoiceController : public QObject {
    Q_OBJECT
    Q_PROPERTY(QString statusText READ statusText NOTIFY changed)
    Q_PROPERTY(QString keyHint READ keyHint NOTIFY changed)
    Q_PROPERTY(QString notice READ notice NOTIFY changed)
    Q_PROPERTY(bool busy READ busy NOTIFY changed)
    Q_PROPERTY(bool gatewayUp READ gatewayUp NOTIFY changed)
    Q_PROPERTY(int providerIndex READ providerIndex NOTIFY loaded)
    Q_PROPERTY(QString endpoint READ endpoint NOTIFY loaded)
    Q_PROPERTY(QString language READ language NOTIFY loaded)
    Q_PROPERTY(QString model READ model NOTIFY loaded)

public:
    explicit VoiceController(QObject *parent = 0);

    QString statusText() const { return m_statusText; }
    QString keyHint() const { return m_keyHint; }
    QString notice() const { return m_notice; }
    bool busy() const { return m_busy; }
    bool gatewayUp() const { return m_gatewayUp; }
    int providerIndex() const { return m_providerIndex; }
    QString endpoint() const { return m_endpoint; }
    QString language() const { return m_language; }
    QString model() const { return m_model; }

    Q_INVOKABLE void reload();
    Q_INVOKABLE void save(int providerIndex, const QString &apiKey,
                          const QString &endpoint, const QString &language,
                          const QString &model);

signals:
    void changed();
    void loaded();

private slots:
    void onFinished(QNetworkReply *reply);
    void onTimeout();

private:
    void begin(const QString &action);
    void finish(const QString &notice);
    void applyMap(const QVariantMap &map);
    QNetworkRequest requestFor(const QString &url) const;

    QNetworkAccessManager m_network;
    QNetworkReply *m_reply;
    QTimer m_timer;
    QString m_action;
    QString m_statusText;
    QString m_keyHint;
    QString m_notice;
    QString m_endpoint;
    QString m_language;
    QString m_model;
    int m_providerIndex;
    bool m_busy;
    bool m_gatewayUp;
};

#endif
