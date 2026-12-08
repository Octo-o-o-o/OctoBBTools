#include "supportcontroller.h"
#include "i18n.h"

#include <bb/system/Clipboard>
#include <bb/system/InvokeReplyError>
#include <bb/system/InvokeRequest>
#include <bb/system/InvokeTargetReply>
#include <QUrl>

SupportController::SupportController(I18n *i18n, QObject *parent)
    : QObject(parent),
      m_i18n(i18n),
      m_invoker(this),
      m_reply(0),
      m_opening(false)
{
    m_timer.setSingleShot(true);
    connect(&m_timer, SIGNAL(timeout()), this, SLOT(onTimedOut()));
    if (m_i18n) {
        connect(m_i18n, SIGNAL(languageChanged()), this, SLOT(onLanguageChanged()));
    }
}

QString SupportController::trKey(const char *key) const
{
    const QString k = QString::fromLatin1(key);
    return m_i18n ? m_i18n->tr(k) : k;
}

void SupportController::setMessageKey(const char *key)
{
    m_messageKey = QString::fromLatin1(key);
    m_message = m_messageKey.isEmpty() ? QString() : trKey(key);
}

void SupportController::onLanguageChanged()
{
    if (!m_messageKey.isEmpty()) {
        m_message = trKey(m_messageKey.toLatin1().constData());
        emit changed();
    }
}

void SupportController::reset()
{
    if (m_opening) return;
    m_messageKey.clear();
    m_message.clear();
    m_link.clear();
    emit changed();
}

void SupportController::openLink(const QString &id)
{
    if (m_opening) return;
    QString url;
    if (id == "website") {
        url = "https://bbtools.octoooo.com/";
    } else if (id == "studio") {
        url = "https://octoooo.com/";
    } else if (id == "github") {
        url = "https://github.com/Octo-o-o-o/OctoBBTools";
    } else if (id == "volte") {
        url = "https://bb10-volte.octoooo.com/";
    }
    if (url.isEmpty()) return;

    m_link = url;
    setMessageKey("support_opening");
    bb::system::InvokeRequest request;
    request.setTarget("sys.browser");
    request.setAction("bb.action.OPEN");
    request.setUri(QUrl(url));
    bb::system::InvokeTargetReply *reply = m_invoker.invoke(request);
    m_reply = reply;
    m_opening = (reply != 0);
    if (reply) {
        connect(reply, SIGNAL(finished()), this, SLOT(onFinished()));
        m_timer.start(10000);
    } else {
        setMessageKey("support_open_failed");
    }
    emit changed();
}

void SupportController::onFinished()
{
    bb::system::InvokeTargetReply *reply = qobject_cast<bb::system::InvokeTargetReply *>(sender());
    if (!reply || reply != m_reply) return;
    m_timer.stop();
    if (reply->error() == bb::system::InvokeReplyError::None) {
        setMessageKey("support_opened");
    } else {
        setMessageKey("support_open_failed");
    }
    m_opening = false;
    m_reply = 0;
    reply->deleteLater();
    emit changed();
}

void SupportController::onTimedOut()
{
    if (m_reply) {
        disconnect(m_reply, 0, this, 0);
        m_reply->deleteLater();
        m_reply = 0;
    }
    m_opening = false;
    setMessageKey("support_open_failed");
    emit changed();
}

void SupportController::copyLink()
{
    if (m_link.isEmpty()) return;
    bb::system::Clipboard clipboard;
    if (clipboard.insert("text/plain", m_link.toUtf8())) {
        setMessageKey("support_copied");
    } else {
        setMessageKey("support_copy_failed");
    }
    emit changed();
}
