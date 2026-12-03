import bb.cascades 1.4
import bb.system 1.2

NavigationPane {
    id: nav
    peekEnabled: true

    Menu.definition: MenuDefinition {
        actions: [
            ActionItem {
                title: "\u5237\u65b0\u72b6\u6001"
                imageSource: "asset:///icons/ic_refresh.png"
                enabled: !tools.busy
                onTriggered: tools.refresh()
            },
            ActionItem {
                title: "\u5173\u4e8e OctoLab"
                imageSource: "asset:///icons/ic_about.png"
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
            acceptAction: ActionItem {
                title: "OctoLab"
                enabled: !tools.busy
                onTriggered: nav.showAbout()
            }
        }

        actions: [
            ActionItem {
                title: "\u4e00\u952e\u5b89\u88c5"
                imageSource: "asset:///icons/ic_install.png"
                ActionBar.placement: ActionBarPlacement.OnBar
                enabled: !tools.busy && tools.canInstallAll
                shortcuts: [ Shortcut { key: "I" } ]
                onTriggered: tools.installAll()
            },
            ActionItem {
                title: "\u5237\u65b0\u72b6\u6001"
                imageSource: "asset:///icons/ic_refresh.png"
                ActionBar.placement: ActionBarPlacement.OnBar
                enabled: !tools.busy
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
                title: "\u5173\u4e8e OctoLab"
                imageSource: "asset:///icons/ic_about.png"
                enabled: !tools.busy
                shortcuts: [ Shortcut { key: "A" } ]
                onTriggered: nav.showAbout()
            }
        ]

        // Brand01 · 墨赭 (宣纸 Light Edition — matches bbtools.octoooo.com)
        Container {
            background: Color.create("#F6F3EC")
            layout: StackLayout { orientation: LayoutOrientation.TopToBottom }
            horizontalAlignment: HorizontalAlignment.Fill
            verticalAlignment: VerticalAlignment.Fill

            // 1. Compact Brand & Live Status Strip
            Container {
                background: Color.create("#F1EDE4")
                horizontalAlignment: HorizontalAlignment.Fill
                leftPadding: 20
                rightPadding: 20
                topPadding: 14
                bottomPadding: 14
                layout: StackLayout { orientation: LayoutOrientation.LeftToRight }

                ImageView {
                    imageSource: "asset:///brand-mark.png"
                    scalingMethod: ScalingMethod.AspectFit
                    preferredWidth: ui.du(4.5)
                    preferredHeight: ui.du(4.5)
                    verticalAlignment: VerticalAlignment.Center
                }

                Container {
                    leftPadding: 12
                    rightPadding: 8
                    verticalAlignment: VerticalAlignment.Center
                    layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                    layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                    Container {
                        layout: StackLayout { orientation: LayoutOrientation.LeftToRight }
                        Label {
                            text: "Octo"
                            textStyle.color: Color.create("#1C201D")
                            textStyle.fontSize: FontSize.Small
                            textStyle.fontWeight: FontWeight.Bold
                            rightMargin: 0
                        }
                        Label {
                            text: "BB"
                            textStyle.color: Color.create("#9E4B2E")
                            textStyle.fontSize: FontSize.Small
                            textStyle.fontWeight: FontWeight.Bold
                            leftMargin: 0
                            rightMargin: 0
                        }
                        Label {
                            text: "Tools"
                            textStyle.color: Color.create("#1C201D")
                            textStyle.fontSize: FontSize.Small
                            textStyle.fontWeight: FontWeight.Bold
                            leftMargin: 0
                        }
                    }

                    Label {
                        text: tools.statusText
                        multiline: true
                        textFormat: TextFormat.Plain
                        textStyle.color: Color.create("#555B55")
                        textStyle.fontSize: FontSize.XXSmall
                        topMargin: 2
                    }
                }

                ActivityIndicator {
                    visible: tools.working
                    running: visible
                    preferredWidth: ui.du(4.2)
                    preferredHeight: ui.du(4.2)
                    rightMargin: ui.du(0.9)
                    verticalAlignment: VerticalAlignment.Center
                }

                // Readiness Badge (forest green when all ready, warm copper otherwise)
                Container {
                    verticalAlignment: VerticalAlignment.Center
                    background: tools.allReady ? Color.create("#A9CEB8") : Color.create("#D8A692")
                    leftPadding: 2
                    rightPadding: 2
                    topPadding: 2
                    bottomPadding: 2
                    Container {
                        background: tools.allReady ? Color.create("#EAF3ED") : Color.create("#F7EDE8")
                        leftPadding: 12
                        rightPadding: 12
                        topPadding: 6
                        bottomPadding: 6
                        Label {
                            text: tools.readySummary
                            textStyle.color: tools.allReady ? Color.create("#236542") : Color.create("#9E4B2E")
                            textStyle.fontSize: FontSize.XXSmall
                            textStyle.fontWeight: FontWeight.Bold
                        }
                    }
                }
            }

            // Signature Brand01 Copper Hairline Rail
            Container {
                horizontalAlignment: HorizontalAlignment.Fill
                preferredHeight: ui.px(2)
                background: Color.create("#DCDAD0")
                layout: StackLayout { orientation: LayoutOrientation.LeftToRight }
                Container {
                    preferredWidth: ui.du(12)
                    preferredHeight: ui.px(2)
                    background: Color.create("#B76546")
                }
            }

            // Transient Notice Banner (only visible when there is an actionable alert)
            Container {
                visible: tools.notice.length > 0
                horizontalAlignment: HorizontalAlignment.Fill
                background: Color.create("#F7EDE8")
                leftPadding: 20
                rightPadding: 20
                topPadding: 10
                bottomPadding: 10
                Label {
                    text: tools.notice
                    multiline: true
                    textFormat: TextFormat.Plain
                    textStyle.color: Color.create("#9E4B2E")
                    textStyle.fontSize: FontSize.XXSmall
                    textStyle.fontWeight: FontWeight.W500
                }
            }

            // 2. Capability & Companion App List (Typed delegates for 60fps smooth scroll)
            ListView {
                id: toolList
                horizontalAlignment: HorizontalAlignment.Fill
                layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                dataModel: tools.items

                // Hoisted Light palette constants (avoids per-delegate Color.create allocations)
                property variant cCanvas: Color.create("#F6F3EC")
                property variant cSurface: Color.create("#FFFDFA")
                property variant cLine: Color.create("#DCDAD0")
                property variant cCopperBorder: Color.create("#C98569")
                property variant cCopper: Color.create("#9E4B2E")
                property variant cCopperRail: Color.create("#B76546")
                property variant cOk: Color.create("#236542")
                property variant cInk: Color.create("#1C201D")
                property variant cMuted: Color.create("#555B55")
                property variant cFaint: Color.create("#757C74")
                property variant cPillBg: Color.create("#EFEBE1")
                property variant cPillBorder: Color.create("#CFCBC0")
                property variant cWhite: Color.create("#FFFDFA")
                property bool canMutate: !tools.busy

                function triggerReinstall(indexPath) {
                    tools.reinstallItem(indexPath)
                }

                onTriggered: {
                    tools.activate(indexPath)
                }

                listItemComponents: [
                    // Editorial Section Header
                    ListItemComponent {
                        type: "header"
                        Container {
                            id: headerRoot
                            horizontalAlignment: HorizontalAlignment.Fill
                            background: headerRoot.ListItem.view.cCanvas
                            leftPadding: 20
                            rightPadding: 20
                            topPadding: 14
                            bottomPadding: 6
                            layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                            Container {
                                horizontalAlignment: HorizontalAlignment.Fill
                                layout: StackLayout { orientation: LayoutOrientation.LeftToRight }
                                Label {
                                    text: ListItemData.section_title
                                    layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                                    textStyle.color: headerRoot.ListItem.view.cCopper
                                    textStyle.fontSize: FontSize.XXSmall
                                    textStyle.fontWeight: FontWeight.Bold
                                }
                                Label {
                                    text: ListItemData.section_sub
                                    textStyle.color: headerRoot.ListItem.view.cFaint
                                    textStyle.fontSize: FontSize.XXSmall
                                }
                            }
                            Container {
                                horizontalAlignment: HorizontalAlignment.Fill
                                preferredHeight: 1
                                topMargin: 6
                                background: headerRoot.ListItem.view.cLine
                            }
                        }
                    },

                    // Light-Theme Capability / App Card
                    ListItemComponent {
                        type: "item"
                        Container {
                            id: cardRoot
                            horizontalAlignment: HorizontalAlignment.Fill
                            background: ListItem.view.cCanvas
                            leftPadding: 18
                            rightPadding: 18
                            topPadding: 6
                            bottomPadding: 6

                            contextActions: [
                                ActionSet {
                                    title: ListItemData.title
                                    subtitle: ListItemData.status_badge
                                    ActionItem {
                                        title: "\u91cd\u65b0\u4fee\u590d / \u91cd\u88c5"
                                        imageSource: "asset:///icons/ic_restart.png"
                                        enabled: cardRoot.ListItem.view.canMutate && ListItemData.state !== "checking" && ListItemData.state !== "newer_on_phone" && ListItemData.state !== "unavailable" && ListItemData.id !== "email" && ListItemData.id !== "font"
                                        onTriggered: cardRoot.ListItem.view.triggerReinstall(cardRoot.ListItem.indexPath)
                                    }
                                }
                            ]

                            // Outer hairline frame
                            Container {
                                horizontalAlignment: HorizontalAlignment.Fill
                                background: ListItemData.is_primary_cta ? cardRoot.ListItem.view.cCopperBorder : cardRoot.ListItem.view.cLine
                                leftPadding: 2
                                rightPadding: 2
                                topPadding: 2
                                bottomPadding: 2

                                // Card surface
                                Container {
                                    horizontalAlignment: HorizontalAlignment.Fill
                                    background: cardRoot.ListItem.view.cSurface
                                    layout: StackLayout { orientation: LayoutOrientation.LeftToRight }

                                    // Left Status Rail
                                    Container {
                                        preferredWidth: 6
                                        verticalAlignment: VerticalAlignment.Fill
                                        background: ListItemData.is_ready ? cardRoot.ListItem.view.cOk : cardRoot.ListItem.view.cCopperRail
                                    }

                                    // Title + Status + Description
                                    Container {
                                        layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                                        leftPadding: 14
                                        rightPadding: 10
                                        topPadding: 12
                                        bottomPadding: 12
                                        layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                                        Container {
                                            layout: StackLayout { orientation: LayoutOrientation.LeftToRight }
                                            Label {
                                                text: ListItemData.title
                                                textStyle.color: cardRoot.ListItem.view.cInk
                                                textStyle.fontSize: FontSize.Medium
                                                textStyle.fontWeight: FontWeight.Bold
                                                verticalAlignment: VerticalAlignment.Center
                                                bottomMargin: 0
                                            }
                                            Label {
                                                text: ListItemData.status_badge
                                                leftMargin: 10
                                                textStyle.color: ListItemData.is_ready ? cardRoot.ListItem.view.cOk : cardRoot.ListItem.view.cCopper
                                                textStyle.fontSize: FontSize.XXSmall
                                                textStyle.fontWeight: FontWeight.Bold
                                                verticalAlignment: VerticalAlignment.Center
                                                bottomMargin: 0
                                            }
                                        }

                                        Label {
                                            text: ListItemData.display_detail
                                            multiline: true
                                            textFormat: TextFormat.Plain
                                            textStyle.color: cardRoot.ListItem.view.cMuted
                                            textStyle.fontSize: FontSize.XSmall
                                            topMargin: 4
                                            bottomMargin: 0
                                        }
                                    }

                                    // Right Action Pill
                                    Container {
                                        verticalAlignment: VerticalAlignment.Center
                                        rightMargin: 14
                                        background: ListItemData.is_primary_cta ? cardRoot.ListItem.view.cCopper : cardRoot.ListItem.view.cPillBorder
                                        leftPadding: 2
                                        rightPadding: 2
                                        topPadding: 2
                                        bottomPadding: 2

                                        Container {
                                            minWidth: ui.du(10)
                                            background: ListItemData.is_primary_cta ? cardRoot.ListItem.view.cCopper : cardRoot.ListItem.view.cPillBg
                                            leftPadding: ui.du(1.5)
                                            rightPadding: ui.du(1.5)
                                            topPadding: ui.du(1.0)
                                            bottomPadding: ui.du(1.0)
                                            horizontalAlignment: HorizontalAlignment.Center

                                            Label {
                                                text: ListItemData.action_label
                                                horizontalAlignment: HorizontalAlignment.Center
                                                textStyle.color: ListItemData.is_primary_cta ? cardRoot.ListItem.view.cWhite : cardRoot.ListItem.view.cInk
                                                textStyle.fontSize: FontSize.XSmall
                                                textStyle.fontWeight: FontWeight.Bold
                                                textStyle.textAlign: TextAlign.Center
                                            }
                                        }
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
