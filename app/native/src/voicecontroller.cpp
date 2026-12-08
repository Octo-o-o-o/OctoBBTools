#include "voicecontroller.h"
#include "i18n.h"

#include <bb/data/JsonDataAccess>
#include <QUrl>

using bb::data::JsonDataAccess;

static const char *kProviders[] = {"edge", "deepseek", "azure", "custom", "gemini"};
static const int kProviderCount = 5;

static void appendField(QByteArray &body, const char *name, const QString &value) {
    if (!body.isEmpty()) {
        body += '&';
    }
    body += name;
    body += '=';
    body += QUrl::toPercentEncoding(value);
}

VoiceController::VoiceController(I18n *i18n, QObject *parent)
    : QObject(parent),
      m_i18n(i18n),
      m_reply(0),
      m_providerIndex(0),
      m_busy(false),
      m_gatewayUp(false) {
    m_language = m_i18n ? m_i18n->meta("default_asr_language", "en-US") : QString("en-US");
    m_model = "whisper-1";
    m_statusKey = "voice_status_checking";
    m_keyHintKey = "voice_hint_edge";
    m_statusText = trKey("voice_status_checking");
    m_keyHint = trKey("voice_hint_edge");
    m_timer.setSingleShot(true);
    connect(&m_network, SIGNAL(finished(QNetworkReply*)),
            this, SLOT(onFinished(QNetworkReply*)));
    connect(&m_timer, SIGNAL(timeout()), this, SLOT(onTimeout()));
    if (m_i18n) {
        connect(m_i18n, SIGNAL(languageChanged()), this, SLOT(onLanguageChanged()));
    }
}

QString VoiceController::trKey(const char *key) const {
    const QString k = QString::fromLatin1(key);
    return m_i18n ? m_i18n->tr(k) : k;
}

void VoiceController::onLanguageChanged() {
    if (!m_statusKey.isEmpty()) m_statusText = trKey(m_statusKey.toLatin1().constData());
    if (!m_keyHintKey.isEmpty()) m_keyHint = trKey(m_keyHintKey.toLatin1().constData());
    if (!m_noticeKey.isEmpty()) m_notice = trKey(m_noticeKey.toLatin1().constData());
    emit changed();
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
    m_noticeKey = "";
    m_notice = "";
    emit changed();
}

void VoiceController::finish(const QString &noticeKey) {
    m_busy = false;
    m_noticeKey = noticeKey;
    m_notice = noticeKey.isEmpty() ? QString() : trKey(noticeKey.toLatin1().constData());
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
    } else if (provider == "gemini") {
        m_providerIndex = 4;
    }
    m_endpoint = map.value("endpoint").toString();
    m_language = map.value("language").toString();
    if (m_language.isEmpty()) {
        m_language = m_i18n ? m_i18n->meta("default_asr_language", "en-US") : QString("en-US");
    }
    m_model = map.value("model").toString();
    if (m_model.isEmpty()) {
        m_model = "whisper-1";
    }
    if (provider == "edge") {
        m_keyHintKey = "voice_hint_edge";
    } else if (map.value("has_key").toBool()) {
        m_keyHintKey = "voice_hint_has_key";
    } else {
        m_keyHintKey = "voice_hint_no_key";
    }
    m_keyHint = trKey(m_keyHintKey.toLatin1().constData());
    m_statusKey = m_gatewayUp ? "voice_status_up" : "voice_status_down";
    m_statusText = trKey(m_statusKey.toLatin1().constData());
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
    if (index < 0 || index >= kProviderCount) {
        index = 0;
    }
    QByteArray body;
    appendField(body, "provider", QString::fromLatin1(kProviders[index]));
    appendField(body, "api_key", apiKey);
    appendField(body, "endpoint", endpoint.trimmed());
    appendField(body, "language", language.trimmed().isEmpty()
        ? (m_i18n ? m_i18n->meta("default_asr_language", "en-US") : QString("en-US"))
        : language.trimmed());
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
        m_statusKey = "voice_status_down";
        m_statusText = trKey("voice_status_down");
        finish("voice_err_connect");
        return;
    }
    JsonDataAccess access;
    QVariant parsed = access.loadFromBuffer(payload);
    if (access.hasError() || parsed.type() != QVariant::Map) {
        m_gatewayUp = false;
        m_statusKey = "voice_status_down";
        m_statusText = trKey("voice_status_down");
        finish("voice_err_bad_reply");
        return;
    }
    applyMap(parsed.toMap());
    if (action == "save") {
        finish("voice_saved_notice");
    } else {
        finish("");
    }
    emit loaded();
}
