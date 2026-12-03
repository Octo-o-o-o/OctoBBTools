#include "voicecontroller.h"

#include <bb/data/JsonDataAccess>
#include <QUrl>

using bb::data::JsonDataAccess;

static const char *kProviders[] = {"edge", "deepseek", "azure", "custom"};

static void appendField(QByteArray &body, const char *name, const QString &value) {
    if (!body.isEmpty()) {
        body += '&';
    }
    body += name;
    body += '=';
    body += QUrl::toPercentEncoding(value);
}

VoiceController::VoiceController(QObject *parent)
    : QObject(parent),
      m_reply(0),
      m_providerIndex(0),
      m_busy(false),
      m_gatewayUp(false) {
    m_language = "zh-CN";
    m_model = "whisper-1";
    m_statusText = QString::fromUtf8("正在检查语音服务…");
    m_keyHint = QString::fromUtf8("默认使用免费 Edge，无需配置密钥。");
    m_timer.setSingleShot(true);
    connect(&m_network, SIGNAL(finished(QNetworkReply*)),
            this, SLOT(onFinished(QNetworkReply*)));
    connect(&m_timer, SIGNAL(timeout()), this, SLOT(onTimeout()));
}

QNetworkRequest VoiceController::requestFor(const QString &url) const {
    QUrl parsed(url);
    QNetworkRequest request(parsed);
    request.setRawHeader("Accept", "application/json");
    request.setRawHeader("User-Agent", "octobbtools-voice/1.0");
    return request;
}

void VoiceController::begin(const QString &action) {
    m_action = action;
    m_busy = true;
    m_notice = "";
    emit changed();
}

void VoiceController::finish(const QString &notice) {
    m_busy = false;
    m_notice = notice;
    m_action = "";
    emit changed();
}

void VoiceController::applyMap(const QVariantMap &map) {
    m_gatewayUp = map.value("ok").toBool();
    QString provider = map.value("provider").toString();
    m_providerIndex = 0;
    if (provider == "deepseek") {
        m_providerIndex = 1;
    } else if (provider == "azure") {
        m_providerIndex = 2;
    } else if (provider == "custom") {
        m_providerIndex = 3;
    }
    m_endpoint = map.value("endpoint").toString();
    m_language = map.value("language").toString();
    if (m_language.isEmpty()) {
        m_language = "zh-CN";
    }
    m_model = map.value("model").toString();
    if (m_model.isEmpty()) {
        m_model = "whisper-1";
    }
    if (provider == "edge") {
        m_keyHint = QString::fromUtf8("当前使用免费 Edge，无需填写密钥。");
    } else if (map.value("has_key").toBool()) {
        m_keyHint = QString::fromUtf8("已保存密钥；如需沿用，下方密钥框留空即可。");
    } else {
        m_keyHint = QString::fromUtf8("尚未填写密钥，请在下方输入后保存。");
    }
    if (m_gatewayUp) {
        m_statusText = QString::fromUtf8("语音输入已开启");
    } else {
        m_statusText = QString::fromUtf8("语音输入未开启");
    }
}

void VoiceController::reload() {
    if (m_busy) {
        return;
    }
    begin("reload");
    m_reply = m_network.get(requestFor("http://127.0.0.1:8766/settings.json"));
    m_timer.start(6000);
}

void VoiceController::save(int providerIndex, const QString &apiKey,
                           const QString &endpoint, const QString &language,
                           const QString &model) {
    if (m_busy) {
        return;
    }
    int index = providerIndex;
    if (index < 0 || index > 3) {
        index = 0;
    }
    QByteArray body;
    appendField(body, "provider", QString::fromLatin1(kProviders[index]));
    appendField(body, "api_key", apiKey);
    appendField(body, "endpoint", endpoint.trimmed());
    appendField(body, "language", language.trimmed().isEmpty() ? QString("zh-CN") : language.trimmed());
    appendField(body, "model", model.trimmed().isEmpty() ? QString("whisper-1") : model.trimmed());
    begin("save");
    QNetworkRequest request = requestFor("http://127.0.0.1:8766/settings");
    request.setHeader(QNetworkRequest::ContentTypeHeader,
                      "application/x-www-form-urlencoded");
    m_reply = m_network.post(request, body);
    m_timer.start(6000);
}

void VoiceController::onTimeout() {
    if (m_reply) {
        m_reply->abort();
    }
}

void VoiceController::onFinished(QNetworkReply *reply) {
    if (reply != m_reply) {
        reply->deleteLater();
        return;
    }
    m_timer.stop();
    QString action = m_action;
    m_reply = 0;
    QByteArray payload = reply->readAll();
    bool failed = reply->error() != QNetworkReply::NoError;
    reply->deleteLater();
    if (failed) {
        m_gatewayUp = false;
        m_statusText = QString::fromUtf8("语音输入未开启");
        finish(QString::fromUtf8("当前连不上本机语音服务，请点击下方“重启服务”重新启动。"));
        return;
    }
    JsonDataAccess access;
    QVariant parsed = access.loadFromBuffer(payload);
    if (access.hasError() || parsed.type() != QVariant::Map) {
        m_gatewayUp = false;
        m_statusText = QString::fromUtf8("语音输入未开启");
        finish(QString::fromUtf8("语音服务返回异常，请点击下方“重启服务”重试。"));
        return;
    }
    applyMap(parsed.toMap());
    if (action == "save") {
        finish(QString::fromUtf8("设置已保存。在任意输入框长按 0 键（Passport 长按语音键或点麦克风图标）说话即可转写。"));
    } else {
        finish("");
    }
    emit loaded();
}
