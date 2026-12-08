import bb.cascades 1.4
import bb.system 1.2

NavigationPane {
    id: nav
    peekEnabled: true

    Menu.definition: MenuDefinition {
        actions: [
            ActionItem {
                title: nav.t1("lang_menu", nav.currentLangLabel())
                shortcuts: [ Shortcut { key: "L" } ]
                onTriggered: {
                    nav.reloadLangModel()
                    langSheet.open()
                }
            },
            ActionItem {
                title: nav.t("about_action")
                imageSource: "asset:///icons/ic_about.png"
                shortcuts: [ Shortcut { key: "A" } ]
                onTriggered: nav.showAbout()
            }
        ]
    }

    function t(key) {
        var _r = i18n.revision
        return i18n.tr(key)
    }

    function t1(key, a0) {
        var _r = i18n.revision
        return i18n.tr1(key, String(a0))
    }

    function currentLangLabel() {
        var _r = i18n.revision
        var list = i18n.availableLanguages
        for (var i = 0; i < list.length; ++i) {
            if (list[i].code === i18n.language) {
                return list[i].name || list[i].code
            }
        }
        return i18n.tr("lang_auto")
    }

    function reloadLangModel() {
        langModel.clear()
        var list = i18n.availableLanguages
        var rows = []
        for (var i = 0; i < list.length; ++i) {
            var item = list[i]
            var active = (item.code === i18n.language)
            rows.push({
                code: item.code,
                rawName: item.name,
                title: (active ? "* " : "") + item.name,
                subtitle: item.code === "auto" ? "" : item.code
            })
        }
        langModel.append(rows)
    }

    function showVoice() {
        if (nav.top !== homePage) return
        var page = voicePageDef.createObject()
        nav.push(page)
        voice.reload()
    }

    function showEmail() {
        if (nav.top !== homePage) return
        var page = emailPageDef.createObject()
        nav.push(page)
        if (!tools.emailLoaded) {
            tools.refreshEmail()
        }
    }

    function showFont() {
        if (nav.top !== homePage) return
        var page = fontPageDef.createObject()
        nav.push(page)
        tools.refreshFont()
    }

    function showBar() {
        if (nav.top !== homePage) return
        var page = barPageDef.createObject()
        nav.push(page)
        tools.refreshBar()
    }

    function showAbout() {
        if (nav.top && nav.top.objectName === "aboutPage") return
        var page = aboutPageDef.createObject()
        page.appNavigation = nav
        nav.push(page)
    }

    Page {
        id: homePage

        titleBar: TitleBar {
            title: "OctoBBTools"
        }

        actions: [
            ActionItem {
                title: nav.t("btn_install_all")
                imageSource: "asset:///icons/ic_install.png"
                ActionBar.placement: ActionBarPlacement.OnBar
                enabled: !tools.working && tools.canInstallAll
                shortcuts: [ Shortcut { key: "I" } ]
                onTriggered: tools.installAll()
            },
            ActionItem {
                title: nav.t("btn_refresh_status")
                imageSource: "asset:///icons/ic_refresh.png"
                ActionBar.placement: ActionBarPlacement.OnBar
                enabled: !tools.working
                shortcuts: [ Shortcut { key: "R" } ]
                onTriggered: tools.refresh()
            },
            ActionItem {
                title: nav.t("btn_voice_input")
                imageSource: "asset:///icons/ic_voice.png"
                enabled: !tools.busy
                shortcuts: [ Shortcut { key: "V" } ]
                onTriggered: nav.showVoice()
            },
            ActionItem {
                title: nav.t("btn_system_email")
                imageSource: "asset:///icons/ic_email.png"
                enabled: !tools.busy
                shortcuts: [ Shortcut { key: "E" } ]
                onTriggered: nav.showEmail()
            },
            ActionItem {
                title: nav.t("btn_system_font")
                imageSource: "asset:///icons/ic_font.png"
                enabled: !tools.busy
                shortcuts: [ Shortcut { key: "F" } ]
                onTriggered: nav.showFont()
            },
            ActionItem {
                title: nav.t("btn_install_bar")
                imageSource: "asset:///icons/ic_install.png"
                enabled: !tools.busy
                shortcuts: [ Shortcut { key: "B" } ]
                onTriggered: nav.showBar()
            }
        ]

        Container {
            Header {
                title: nav.t("tools_all_title")
                subtitle: tools.activeAction === "install-all" ? nav.t("tools_installing_all")
                        : tools.activeAction === "inspect" ? nav.t("tools_inspecting") : tools.readySummary
            }

            Label {
                visible: tools.notice.length > 0
                text: tools.statusText + "\n" + tools.notice
                textFormat: TextFormat.Plain
                multiline: true
                leftMargin: ui.du(2)
                rightMargin: ui.du(2)
            }

            ListView {
                id: toolList
                dataModel: tools.items
                layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                property string activeItemId: tools.activeItemId
                property bool busy: tools.busy
                property bool refreshing: tools.refreshing
                property int langRev: i18n.revision

                function trKey(rev, key) { return i18n.tr(key) }
                function tr1Key(rev, key, a0) { return i18n.tr1(key, String(a0)) }
                function activateItem(path) { tools.activate(path) }
                function reinstallItem(path) { tools.reinstallItem(path) }
                onTriggered: tools.activate(indexPath)

                listItemComponents: [
                    ListItemComponent {
                        type: "header"
                        Header { title: ListItemData.section_title }
                    },
                    ListItemComponent {
                        type: "item"
                        CustomListItem {
                            id: row
                            highlightAppearance: HighlightAppearance.None
                            property bool inProgress: row.ListItem.view.activeItemId === ListItemData.id
                            property bool isTool: ListItemData.kind === "tool"
                            contextActions: [
                                ActionSet {
                                    title: ListItemData.title
                                    ActionItem {
                                        title: row.ListItem.view.trKey(row.ListItem.view.langRev, "tools_action_reinstall")
                                        imageSource: "asset:///icons/ic_restart.png"
                                        enabled: !row.isTool && !row.ListItem.view.busy && !row.ListItem.view.refreshing
                                                && ListItemData.state !== "checking" && ListItemData.state !== "newer_on_phone"
                                                && ListItemData.state !== "unavailable"
                                        onTriggered: row.ListItem.view.reinstallItem(row.ListItem.indexPath)
                                    }
                                }
                            ]

                            content: Container {
                                layout: StackLayout { orientation: LayoutOrientation.LeftToRight }
                                leftPadding: ui.du(2)
                                rightPadding: ui.du(2)
                                topPadding: ui.du(1)
                                bottomPadding: ui.du(1)
                                Container {
                                    verticalAlignment: VerticalAlignment.Center
                                    layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                                    Label {
                                        text: ListItemData.title
                                        multiline: true
                                        textStyle.base: SystemDefaults.TextStyles.TitleText
                                    }
                                    Label {
                                        visible: ListItemData.state !== "checking"
                                        text: ListItemData.status_badge + (ListItemData.display_detail ? " · " + ListItemData.display_detail : "")
                                        multiline: true
                                        textStyle.base: SystemDefaults.TextStyles.SubtitleText
                                    }
                                }
                                Container {
                                    layout: DockLayout {}
                                    preferredWidth: ui.du(12)
                                    minHeight: ui.du(7)
                                    verticalAlignment: VerticalAlignment.Center
                                    Button {
                                        visible: !row.inProgress
                                        enabled: !row.ListItem.view.busy && ListItemData.state !== "checking"
                                                && (!row.ListItem.view.refreshing || row.isTool || ListItemData.state === "unavailable")
                                        text: ListItemData.state === "checking" && row.ListItem.view.refreshing
                                                ? row.ListItem.view.trKey(row.ListItem.view.langRev, "tools_checking_detail")
                                                : ListItemData.state === "unavailable"
                                                ? row.ListItem.view.trKey(row.ListItem.view.langRev, "tools_guide")
                                                : ListItemData.action_label
                                        horizontalAlignment: HorizontalAlignment.Fill
                                        verticalAlignment: VerticalAlignment.Center
                                        onClicked: row.ListItem.view.activateItem(row.ListItem.indexPath)
                                    }
                                    ActivityIndicator {
                                        visible: row.inProgress
                                        running: row.inProgress
                                        horizontalAlignment: HorizontalAlignment.Center
                                        verticalAlignment: VerticalAlignment.Center
                                        preferredWidth: ui.du(5)
                                        preferredHeight: ui.du(5)
                                        accessibility.name: row.ListItem.view.tr1Key(row.ListItem.view.langRev, "tools_accessibility_busy", ListItemData.title)
                                    }
                                }
                            }
                        }
                    }
                ]
            }
        }
    }

    attachedObjects: [
        ComponentDefinition {
            id: voicePageDef
            source: "VoicePage.qml"
        },
        ComponentDefinition {
            id: emailPageDef
            source: "EmailPage.qml"
        },
        ComponentDefinition {
            id: fontPageDef
            source: "FontPage.qml"
        },
        ComponentDefinition {
            id: barPageDef
            source: "BarPage.qml"
        },
        ComponentDefinition {
            id: aboutPageDef
            source: "AboutPage.qml"
        },
        SystemToast {
            id: toast
            position: SystemUiPosition.BottomCenter
        },
        SystemDialog {
            id: browserGuideDialog
            title: nav.t("browser_guide_title")
            body: nav.t("browser_guide_body")
            confirmButton.label: nav.t("btn_ok")
            cancelButton.label: ""
        },
        Sheet {
            id: langSheet
            Page {
                titleBar: TitleBar {
                    title: nav.t("lang_title")
                    dismissAction: ActionItem {
                        title: nav.t("btn_close")
                        onTriggered: langSheet.close()
                    }
                }
                ListView {
                    dataModel: ArrayDataModel { id: langModel }
                    onTriggered: {
                        var item = langModel.data(indexPath)
                        if (item && item.code) {
                            i18n.setLanguage(item.code)
                            langSheet.close()
                            toast.body = nav.t1("lang_switched", item.rawName)
                            toast.show()
                        }
                    }
                    listItemComponents: [
                        ListItemComponent {
                            type: ""
                            StandardListItem {
                                title: ListItemData.title
                                description: ListItemData.subtitle
                            }
                        }
                    ]
                }
            }
        }
    ]

    onPopTransitionEnded: {
        if (page.cleanup) page.cleanup()
        page.destroy()
    }

    onCreationCompleted: {
        tools.openVoicePage.connect(nav.showVoice)
        tools.openEmailPage.connect(nav.showEmail)
        tools.openFontPage.connect(nav.showFont)
        tools.openBarPage.connect(nav.showBar)
        tools.openAboutPage.connect(nav.showAbout)
        tools.toastMessage.connect(function(text) {
            toast.body = text
            toast.show()
        })
        tools.browserGuideNeeded.connect(function() {
            browserGuideDialog.show()
        })
        i18n.languageChanged.connect(nav.reloadLangModel)
        nav.reloadLangModel()
    }
}
