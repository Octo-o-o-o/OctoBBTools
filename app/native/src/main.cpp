#include "i18n.h"
#include "supportcontroller.h"
#include "toolscontroller.h"
#include "voicecontroller.h"

#include <bb/cascades/AbstractPane>
#include <bb/cascades/Application>
#include <bb/cascades/Color>
#include <bb/cascades/QmlDocument>
#include <bb/cascades/ThemeSupport>
#include <bb/cascades/VisualStyle>
#include <QCoreApplication>
#include <QDeclarativeError>
#include <QDir>
#include <QFile>
#include <QTimer>

static const char *debugDir()
{
    return "/accounts/1000/shared/misc/octobbtools";
}

static void note(const char *text)
{
    QDir().mkpath(debugDir());
    QFile log(QString::fromLatin1("%1/debug-main.txt").arg(debugDir()));
    if (log.size() > 65536) {
        log.open(QIODevice::WriteOnly | QIODevice::Truncate);
    } else {
        log.open(QIODevice::WriteOnly | QIODevice::Append);
    }
    log.write(text);
    log.write("\n");
}

int main(int argc, char **argv)
{
    note("main");
    bb::cascades::Application app(argc, argv);
    QCoreApplication::setOrganizationName("OctoLab");
    QCoreApplication::setApplicationName("OctoBBTools");
    if (app.themeSupport()) {
        // Brand01 · 墨赭 (宣纸 Light) + Sacred Copper accent
        app.themeSupport()->setVisualStyleAndPrimaryColor(
            bb::cascades::VisualStyle::Bright,
            bb::cascades::Color::fromARGB(0xff9E4B2E),
            bb::cascades::Color::fromARGB(0xffB76546));
    }
    I18n i18n(QString("OctoLab"), QString("OctoBBTools"), &app);
    const QString appI18n = QCoreApplication::applicationDirPath() + "/assets/i18n";
    const QString altI18n = QCoreApplication::applicationDirPath() + "/../assets/i18n";
    const QString i18nDir = QDir(appI18n).exists() ? appI18n : altI18n;
    i18n.loadFromDirectory(i18nDir);
    ToolsController tools(&i18n, &app);
    VoiceController voice(&i18n, &app);
    SupportController support(&i18n, &app);

    bb::cascades::QmlDocument *document = bb::cascades::QmlDocument::create("asset:///main.qml").parent(&app);
    if (!document || document->hasErrors()) {
        QDir().mkpath(debugDir());
        QFile log(QString::fromLatin1("%1/debug-qml.txt").arg(debugDir()));
        log.open(QIODevice::WriteOnly | QIODevice::Truncate);
        log.write("load\n");
        if (document) {
            const QList<QDeclarativeError> errors = document->errors();
            for (int i = 0; i < errors.size(); ++i) {
                log.write(errors.at(i).toString().toUtf8());
                log.write("\n");
            }
        }
        return 1;
    }
    document->documentContext()->setContextProperty("i18n", &i18n);
    document->documentContext()->setContextProperty("tools", &tools);
    document->documentContext()->setContextProperty("voice", &voice);
    document->documentContext()->setContextProperty("support", &support);
    bb::cascades::AbstractPane *scene = document->createRootObject<bb::cascades::AbstractPane>();
    if (!scene) {
        note("no-scene");
        return 1;
    }
    note("scene");
    app.setScene(scene);
    // Defer initial load until the event loop starts so frame 1 paints immediately (<50ms)
    QTimer::singleShot(0, &tools, SLOT(initialize()));
    return bb::cascades::Application::exec();
}
