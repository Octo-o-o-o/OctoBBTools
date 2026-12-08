import bb.cascades 1.4

Page {
    id: barRoot

    function formatInstalled() {
        var _r = i18n.revision
        if (!tools.barInstalledVersion || tools.barInstalledVersion.length === 0) {
            return i18n.tr("bar_installed_none")
        }
        return i18n.tr1("bar_installed_ver", tools.barInstalledVersion)
    }

    function t(key) {
        var _r = i18n.revision
        return i18n.tr(key)
    }

    function t2(key, a0, a1) {
        var _r = i18n.revision
        return i18n.tr2(key, String(a0), String(a1))
    }

    titleBar: TitleBar {
        title: barRoot.t("bar_page_title")
    }

    actions: [
        ActionItem {
            title: barRoot.t("btn_refresh")
            imageSource: "asset:///icons/ic_refresh.png"
            ActionBar.placement: ActionBarPlacement.OnBar
            enabled: !tools.busy
            shortcuts: [ Shortcut { key: "R" } ]
            onTriggered: tools.refreshBar()
        },
        ActionItem {
            title: barRoot.t("bar_browse_btn")
            imageSource: "asset:///icons/ic_install.png"
            ActionBar.placement: ActionBarPlacement.OnBar
            enabled: !tools.busy
            onTriggered: tools.pickBarFile()
        }
    ]

    Container {
        horizontalAlignment: HorizontalAlignment.Fill
        verticalAlignment: VerticalAlignment.Fill
        background: Color.create("#F6F3EC")
        leftPadding: 18
        rightPadding: 18
        topPadding: 16
        bottomPadding: 12
        layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

        Label {
            text: tools.barStatusText
            multiline: true
            textFormat: TextFormat.Plain
            textStyle.color: Color.create("#2C2825")
            textStyle.fontSize: FontSize.XSmall
        }

        Label {
            visible: tools.barNotice.length > 0
            text: tools.barNotice
            multiline: true
            textFormat: TextFormat.Plain
            textStyle.color: Color.create("#9E4B2E")
            textStyle.fontSize: FontSize.XXSmall
            topMargin: 6
        }

        Container {
            visible: tools.barState.length > 0
            horizontalAlignment: HorizontalAlignment.Fill
            topMargin: 12
            background: Color.create("#DCDAD0")
            leftPadding: 2
            rightPadding: 2
            topPadding: 2
            bottomPadding: 2

            Container {
                horizontalAlignment: HorizontalAlignment.Fill
                background: Color.create("#FFFDFA")
                leftPadding: 14
                rightPadding: 14
                topPadding: 12
                bottomPadding: 12
                layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                Label {
                    text: tools.barName
                    textFormat: TextFormat.Plain
                    textStyle.color: Color.create("#2C2825")
                    textStyle.fontSize: FontSize.Small
                    textStyle.fontWeight: FontWeight.Bold
                }
                Label {
                    text: tools.barPackage
                    textFormat: TextFormat.Plain
                    textStyle.color: Color.create("#555B55")
                    textStyle.fontSize: FontSize.XXSmall
                    topMargin: 4
                }
                Label {
                    text: barRoot.t2("bar_version_size", tools.barVersion, tools.barSizeText)
                    textFormat: TextFormat.Plain
                    textStyle.color: Color.create("#555B55")
                    textStyle.fontSize: FontSize.XXSmall
                    topMargin: 2
                }
                Label {
                    text: tools.barPathText
                    multiline: true
                    textFormat: TextFormat.Plain
                    textStyle.color: Color.create("#555B55")
                    textStyle.fontSize: FontSize.XXSmall
                    topMargin: 2
                }
                Label {
                    text: barRoot.formatInstalled()
                    textFormat: TextFormat.Plain
                    textStyle.color: Color.create("#236542")
                    textStyle.fontSize: FontSize.XXSmall
                    topMargin: 4
                }
                Label {
                    visible: tools.barReason.length > 0
                    text: tools.barReason
                    multiline: true
                    textFormat: TextFormat.Plain
                    textStyle.color: Color.create("#9E4B2E")
                    textStyle.fontSize: FontSize.XXSmall
                    topMargin: 4
                }
                Label {
                    visible: tools.barPackage == "com.octoooo.octobbtools" && tools.barCanInstall
                    text: barRoot.t("bar_self_reinstall_warn")
                    multiline: true
                    textFormat: TextFormat.Plain
                    textStyle.color: Color.create("#9E4B2E")
                    textStyle.fontSize: FontSize.XXSmall
                    topMargin: 4
                }

                Button {
                    visible: tools.barCanInstall
                    enabled: !tools.busy
                    horizontalAlignment: HorizontalAlignment.Fill
                    topMargin: 10
                    text: tools.barState == "installed" ? barRoot.t("bar_btn_overwrite") : barRoot.t("bar_btn_install")
                    onClicked: tools.installSelectedBar()
                }
                Button {
                    visible: tools.barCanOpen
                    enabled: !tools.busy
                    horizontalAlignment: HorizontalAlignment.Fill
                    topMargin: 8
                    text: barRoot.t("bar_btn_open")
                    onClicked: tools.openSelectedBar()
                }
            }
        }

        ListView {
            layoutProperties: StackLayoutProperties { spaceQuota: 1 }
            horizontalAlignment: HorizontalAlignment.Fill
            verticalAlignment: VerticalAlignment.Fill
            topMargin: 12
            dataModel: tools.barItems
            onTriggered: {
                tools.selectBar(indexPath)
            }
            listItemComponents: [
                ListItemComponent {
                    type: "item"
                    Container {
                        horizontalAlignment: HorizontalAlignment.Fill
                        background: Color.create("#FFFDFA")
                        leftPadding: 12
                        rightPadding: 12
                        topPadding: 10
                        bottomPadding: 10
                        bottomMargin: 8
                        layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                        Label {
                            text: ListItemData.name + "  " + ListItemData.version
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#2C2825")
                            textStyle.fontSize: FontSize.XSmall
                            textStyle.fontWeight: FontWeight.W500
                        }
                        Label {
                            text: ListItemData.status_label + " \u00b7 " + ListItemData.short_path
                            multiline: true
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#555B55")
                            textStyle.fontSize: FontSize.XXSmall
                            topMargin: 2
                        }
                    }
                }
            ]
        }
    }
}
