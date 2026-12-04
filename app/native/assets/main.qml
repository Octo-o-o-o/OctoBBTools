import bb.cascades 1.4
import bb.system 1.2

NavigationPane {
    id: nav
    peekEnabled: true

    Menu.definition: MenuDefinition {
        actions: [
            ActionItem {
                title: "\u5173\u4e8e OctoLab"
                imageSource: "asset:///icons/ic_about.png"
                shortcuts: [ Shortcut { key: "A" } ]
                onTriggered: nav.showAbout()
            }
        ]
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
                title: "\u4e00\u952e\u5b89\u88c5"
                imageSource: "asset:///icons/ic_install.png"
                ActionBar.placement: ActionBarPlacement.OnBar
                enabled: !tools.working && tools.canInstallAll
                shortcuts: [ Shortcut { key: "I" } ]
                onTriggered: tools.installAll()
            },
            ActionItem {
                title: "\u5237\u65b0\u72b6\u6001"
                imageSource: "asset:///icons/ic_refresh.png"
                ActionBar.placement: ActionBarPlacement.OnBar
                enabled: !tools.working
                shortcuts: [ Shortcut { key: "R" } ]
                onTriggered: tools.refresh()
            },
            ActionItem {
                title: "\u8bed\u97f3\u8f93\u5165"
                imageSource: "asset:///icons/ic_voice.png"
                enabled: !tools.busy
                shortcuts: [ Shortcut { key: "V" } ]
                onTriggered: nav.showVoice()
            },
            ActionItem {
                title: "\u7cfb\u7edf\u90ae\u7bb1"
                imageSource: "asset:///icons/ic_email.png"
                enabled: !tools.busy
                shortcuts: [ Shortcut { key: "E" } ]
                onTriggered: nav.showEmail()
            },
            ActionItem {
                title: "\u7cfb\u7edf\u5b57\u4f53"
                imageSource: "asset:///icons/ic_font.png"
                enabled: !tools.busy
                shortcuts: [ Shortcut { key: "F" } ]
                onTriggered: nav.showFont()
            },
            ActionItem {
                title: "\u5b89\u88c5 BAR"
                imageSource: "asset:///icons/ic_install.png"
                enabled: !tools.busy
                shortcuts: [ Shortcut { key: "B" } ]
                onTriggered: nav.showBar()
            }
        ]

        Container {
            Header {
                title: "全部工具"
                subtitle: tools.activeAction === "install-all" ? "正在一键安装…"
                        : tools.activeAction === "inspect" ? "正在检测…" : tools.readySummary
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
                                        title: "重新修复 / 重装"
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
                                        text: ListItemData.state === "checking" && row.ListItem.view.refreshing ? "检测中"
                                                : ListItemData.state === "unavailable" ? "说明" : ListItemData.action_label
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
                                        accessibility.name: ListItemData.title + "，处理中"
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
            title: "\u5982\u4f55\u5b89\u88c5 BB-Chromium"
            body: "BB-Chromium \u5b89\u88c5\u5305\u7ea6 60 MB\uff0c\u4e3a\u4fdd\u6301\u5de5\u5177\u7bb1\u8f7b\u5de7\uff0c\u672a\u5185\u7f6e\u5728\u672c\u5305\u4e2d\u3002\n\n\u8bf7\u4ece\u5b98\u7f51\u4e0b\u8f7d bb10-browser.bar \u5e76\u590d\u5236\u5230\u624b\u673a\u7684 downloads \u76ee\u5f55\uff0c\u7136\u540e\u56de\u5230\u8fd9\u91cc\u70b9\u51fb\u201cBB-Chromium\u201d\u5373\u53ef\u4e00\u952e\u79bb\u7ebf\u5b89\u88c5\u3002"
            confirmButton.label: "\u77e5\u9053\u4e86"
            cancelButton.label: ""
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
    }
}
