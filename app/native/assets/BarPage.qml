import bb.cascades 1.4

Page {
    id: barRoot

    function formatInstalled() {
        if (!tools.barInstalledVersion || tools.barInstalledVersion.length === 0) {
            return "\u624b\u673a\u672a\u5b89\u88c5"
        }
        return "\u624b\u673a\u5df2\u88c5 " + tools.barInstalledVersion
    }

    titleBar: TitleBar {
        title: "\u5b89\u88c5 BAR"
    }

    actions: [
        ActionItem {
            title: "\u5237\u65b0\u5217\u8868"
            imageSource: "asset:///icons/ic_refresh.png"
            ActionBar.placement: ActionBarPlacement.OnBar
            enabled: !tools.busy
            shortcuts: [ Shortcut { key: "R" } ]
            onTriggered: tools.refreshBar()
        },
        ActionItem {
            title: "\u6d4f\u89c8\u6587\u4ef6"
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
                    text: "\u7248\u672c " + tools.barVersion + " \u00b7 " + tools.barSizeText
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
                    text: "覆盖安装工具箱后，当前界面可能会被系统换掉。"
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
                    text: tools.barState == "installed" ? "\u8986\u76d6\u5b89\u88c5" : "\u5b89\u88c5"
                    onClicked: tools.installSelectedBar()
                }
                Button {
                    visible: tools.barCanOpen
                    enabled: !tools.busy
                    horizontalAlignment: HorizontalAlignment.Fill
                    topMargin: 8
                    text: "\u6253\u5f00"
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
