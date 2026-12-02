#include "supportcontroller.h"

#include <bb/system/Clipboard>
#include <bb/system/InvokeReplyError>
#include <bb/system/InvokeRequest>
#include <bb/system/InvokeTargetReply>
#include <QUrl>

static QString s_zh(const char *utf8)
{
    return QString::fromUtf8(utf8);
}

SupportController::SupportController(QObject *parent)
    : QObject(parent),
      m_invoker(this),
      m_reply(0),
      m_opening(false)
{
    m_timer.setSingleShot(true);
    connect(&m_timer, SIGNAL(timeout()), this, SLOT(onTimedOut()));
}

void SupportController::reset()
{
    if (m_opening) return;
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
    m_message = s_zh("正在打开浏览器…");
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
        m_message = s_zh("未能打开浏览器，可复制下方链接到其他设备打开。");
    }
    emit changed();
}

void SupportController::onFinished()
{
    bb::system::InvokeTargetReply *reply = qobject_cast<bb::system::InvokeTargetReply *>(sender());
    if (!reply || reply != m_reply) return;
    m_timer.stop();
    if (reply->error() == bb::system::InvokeReplyError::None) {
        m_message = s_zh("已交给浏览器打开。若无法加载，可复制下方链接。");
    } else {
        m_message = s_zh("未能打开浏览器，可复制下方链接到其他设备打开。");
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
    m_message = s_zh("未能打开浏览器，可复制下方链接到其他设备打开。");
    emit changed();
}

void SupportController::copyLink()
{
    if (m_link.isEmpty()) return;
    bb::system::Clipboard clipboard;
    if (clipboard.insert("text/plain", m_link.toUtf8())) {
        m_message = s_zh("链接已复制到剪贴板。");
    } else {
        m_message = s_zh("复制失败，请手动输入上方链接。");
    }
    emit changed();
}
