#ifndef OCTOBBTOOLS_SUPPORT_CONTROLLER_H
#define OCTOBBTOOLS_SUPPORT_CONTROLLER_H

#include <QObject>
#include <QTimer>
#include <bb/system/InvokeManager>

class I18n;

class SupportController : public QObject {
    Q_OBJECT
    Q_PROPERTY(QString message READ message NOTIFY changed)
    Q_PROPERTY(QString lastLink READ lastLink NOTIFY changed)
    Q_PROPERTY(bool opening READ opening NOTIFY changed)

public:
    explicit SupportController(I18n *i18n = 0, QObject *parent = 0);

    QString message() const { return m_message; }
    QString lastLink() const { return m_link; }
    bool opening() const { return m_opening; }

    Q_INVOKABLE void openLink(const QString &id);
    Q_INVOKABLE void copyLink();
    Q_INVOKABLE void reset();

signals:
    void changed();

private slots:
    void onFinished();
    void onTimedOut();
    void onLanguageChanged();

private:
    QString trKey(const char *key) const;
    void setMessageKey(const char *key);

    I18n *m_i18n;
    bb::system::InvokeManager m_invoker;
    QObject *m_reply;
    QTimer m_timer;
    QString m_messageKey;
    QString m_message;
    QString m_link;
    bool m_opening;
};

#endif
