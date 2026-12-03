import bb.cascades 1.4
import bb.system 1.2

Page {
    id: fontRoot

    property bool syncingOptions: false
    property string lastCandidatesKey: ""

    function formatShortPath(p) {
        if (!p || p.length === 0) return ""
        var s = p
        if (s.indexOf("/accounts/1000/shared/") === 0) {
            return s.substring(22)
        }
        if (s.indexOf("/accounts/1000/removable/") === 0) {
            return s.substring(25)
        }
        return s
    }

    function syncCandidateBox() {
        var list = tools.fontCandidates
        var keyParts = []
        if (list && list.length > 0) {
            for (var i = 0; i < list.length; ++i) {
                keyParts.push(list[i].path + "|" + list[i].size)
            }
        }
        var nextKey = keyParts.join("\n")
        syncingOptions = true
        if (nextKey !== lastCandidatesKey) {
            lastCandidatesKey = nextKey
            candidateBox.removeAll()
            if (list && list.length > 0) {
                for (var j = 0; j < list.length; ++j) {
                    var opt = optionDef.createObject()
                    opt.text = list[j].label
                    opt.value = list[j].path
                    if (list[j].path === tools.fontRegularPath) {
                        opt.selected = true
                    }
                    candidateBox.add(opt)
                }
            }
        } else if (list && list.length > 0) {
            for (var k = 0; k < candidateBox.count(); ++k) {
                var item = candidateBox.at(k)
                if (item.value === tools.fontRegularPath) {
                    candidateBox.setSelectedIndex(k)
                    break
                }
            }
        }
        syncingOptions = false
    }

    function cleanup() {
        tools.fontChanged.disconnect(fontRoot.syncCandidateBox)
    }

    titleBar: TitleBar {
        title: "\u7cfb\u7edf\u5b57\u4f53"
    }

    actions: [
        ActionItem {
            title: "\u5237\u65b0\u5217\u8868"
            imageSource: "asset:///icons/ic_refresh.png"
            ActionBar.placement: ActionBarPlacement.OnBar
            enabled: !tools.busy
            shortcuts: [ Shortcut { key: "R" } ]
            onTriggered: tools.refreshFont()
        },
        ActionItem {
            title: "\u91cd\u542f\u5e94\u7528"
            imageSource: "asset:///icons/ic_restart.png"
            ActionBar.placement: ActionBarPlacement.OnBar
            enabled: !tools.busy
            onTriggered: tools.restartFontApps()
        }
    ]

    ScrollView {
        horizontalAlignment: HorizontalAlignment.Fill
        verticalAlignment: VerticalAlignment.Fill
        scrollViewProperties.scrollMode: ScrollMode.Vertical

        Container {
            horizontalAlignment: HorizontalAlignment.Fill
            background: Color.create("#F6F3EC")
            leftPadding: 18
            rightPadding: 18
            topPadding: 16
            bottomPadding: 28
            layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

            // 1. Live System Font Status Card
            Container {
                horizontalAlignment: HorizontalAlignment.Fill
                background: Color.create("#DCDAD0")
                leftPadding: 2
                rightPadding: 2
                topPadding: 2
                bottomPadding: 2

                Container {
                    horizontalAlignment: HorizontalAlignment.Fill
                    background: Color.create("#FFFDFA")
                    layout: StackLayout { orientation: LayoutOrientation.LeftToRight }

                    Container {
                        preferredWidth: 6
                        verticalAlignment: VerticalAlignment.Fill
                        background: tools.fontActive ? Color.create("#236542") : Color.create("#B76546")
                    }

                    Container {
                        layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                        leftPadding: 14
                        rightPadding: 12
                        topPadding: 14
                        bottomPadding: 14
                        layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                        Label {
                            text: tools.fontStatusText
                            multiline: true
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#1C201D")
                            textStyle.fontSize: FontSize.Medium
                            textStyle.fontWeight: FontWeight.Bold
                        }

                        Label {
                            text: tools.fontDetailText
                            multiline: true
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#555B55")
                            textStyle.fontSize: FontSize.XSmall
                            topMargin: 6
                        }

                        Label {
                            visible: tools.fontNotice.length > 0
                            text: tools.fontNotice
                            multiline: true
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#9E4B2E")
                            textStyle.fontSize: FontSize.XSmall
                            textStyle.fontWeight: FontWeight.W500
                            topMargin: 8
                        }
                    }

                    ActivityIndicator {
                        visible: tools.working
                        running: visible
                        preferredWidth: ui.du(4.5)
                        preferredHeight: ui.du(4.5)
                        rightMargin: ui.du(1.2)
                        verticalAlignment: VerticalAlignment.Center
                    }
                }
            }

            // 2. Select & Apply Custom Font Card
            Container {
                horizontalAlignment: HorizontalAlignment.Fill
                topMargin: 14
                background: Color.create("#DCDAD0")
                leftPadding: 2
                rightPadding: 2
                topPadding: 2
                bottomPadding: 2

                Container {
                    horizontalAlignment: HorizontalAlignment.Fill
                    background: Color.create("#FFFDFA")
                    leftPadding: 16
                    rightPadding: 16
                    topPadding: 16
                    bottomPadding: 16
                    layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                    Label {
                        text: "\u9009\u62e9\u81ea\u5b9a\u4e49\u5b57\u4f53 (.ttf)"
                        textStyle.color: Color.create("#9E4B2E")
                        textStyle.fontSize: FontSize.XXSmall
                        textStyle.fontWeight: FontWeight.Bold
                        bottomMargin: 8
                    }

                    DropDown {
                        id: candidateBox
                        visible: tools.fontCandidates.length > 0
                        title: "\u5feb\u901f\u9009\u62e9\u5df2\u53d1\u73b0\u5b57\u4f53"
                        enabled: !tools.busy
                        onSelectedOptionChanged: {
                            if (fontRoot.syncingOptions || !selectedOption) return
                            if (selectedOption.value) {
                                tools.setFontRegularPath(selectedOption.value)
                            }
                        }
                    }

                    Label {
                        visible: tools.fontCandidates.length === 0
                        text: "\u672a\u5728 downloads / documents / misc \u76ee\u5f55\u53d1\u73b0 .ttf \u5b57\u4f53\uff0c\u53ef\u70b9\u4e0b\u65b9\u6d4f\u89c8\u624b\u673a\u6587\u4ef6\u9009\u62e9\u3002"
                        multiline: true
                        textFormat: TextFormat.Plain
                        textStyle.color: Color.create("#555B55")
                        textStyle.fontSize: FontSize.XSmall
                        bottomMargin: 6
                    }

                    Button {
                        text: "\u6d4f\u89c8\u624b\u673a\u9009\u62e9\u5e38\u89c4\u5b57\u4f53 (.ttf)"
                        horizontalAlignment: HorizontalAlignment.Fill
                        topMargin: 10
                        enabled: !tools.busy
                        onClicked: tools.pickFontFile(false)
                    }

                    Label {
                        visible: tools.fontRegularPath.length > 0
                        text: "\u5df2\u9009\u5e38\u89c4\uff1a" + fontRoot.formatShortPath(tools.fontRegularPath)
                        multiline: true
                        textFormat: TextFormat.Plain
                        textStyle.color: Color.create("#236542")
                        textStyle.fontSize: FontSize.XXSmall
                        textStyle.fontWeight: FontWeight.W500
                        topMargin: 8
                    }

                    CheckBox {
                        id: separateBoldCheck
                        text: "\u5355\u72ec\u6307\u5b9a\u7c97\u4f53\u5b57\u4f53 (.ttf)\uff08\u53ef\u9009\uff09"
                        enabled: !tools.busy
                        topMargin: 12
                    }

                    Container {
                        visible: separateBoldCheck.checked
                        horizontalAlignment: HorizontalAlignment.Fill
                        topPadding: 8
                        layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                        Button {
                            text: "\u6d4f\u89c8\u624b\u673a\u9009\u62e9\u7c97\u4f53\u5b57\u4f53 (.ttf)"
                            horizontalAlignment: HorizontalAlignment.Fill
                            enabled: !tools.busy
                            onClicked: tools.pickFontFile(true)
                        }

                        Label {
                            visible: tools.fontBoldPath.length > 0
                            text: "\u5df2\u9009\u7c97\u4f53\uff1a" + fontRoot.formatShortPath(tools.fontBoldPath)
                            multiline: true
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#236542")
                            textStyle.fontSize: FontSize.XXSmall
                            textStyle.fontWeight: FontWeight.W500
                            topMargin: 6
                        }

                        Label {
                            text: "\u4e0d\u52fe\u9009\u65f6\uff0c\u5e38\u89c4\u5b57\u4f53\u4f1a\u81ea\u52a8\u540c\u65f6\u8986\u76d6\u5e38\u89c4\u4e0e\u7c97\u4f53\u4e2d\u6587\uff0c\u8282\u7701\u5b58\u50a8\u7a7a\u95f4\u3002"
                            multiline: true
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#555B55")
                            textStyle.fontSize: FontSize.XXSmall
                            topMargin: 6
                        }
                    }

                    Button {
                        text: "\u5e94\u7528\u9009\u4e2d\u5b57\u4f53"
                        horizontalAlignment: HorizontalAlignment.Fill
                        topMargin: 16
                        enabled: !tools.busy && tools.fontRegularPath.length > 0
                        onClicked: tools.applyFont(separateBoldCheck.checked)
                    }
                }
            }

            // 3. Apply Immediately & One-Tap Restore Card
            Container {
                horizontalAlignment: HorizontalAlignment.Fill
                topMargin: 14
                background: Color.create("#DCDAD0")
                leftPadding: 2
                rightPadding: 2
                topPadding: 2
                bottomPadding: 2

                Container {
                    horizontalAlignment: HorizontalAlignment.Fill
                    background: Color.create("#FFFDFA")
                    leftPadding: 16
                    rightPadding: 16
                    topPadding: 16
                    bottomPadding: 16
                    layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                    Label {
                        text: "\u751f\u6548\u4e0e\u8fd8\u539f"
                        textStyle.color: Color.create("#9E4B2E")
                        textStyle.fontSize: FontSize.XXSmall
                        textStyle.fontWeight: FontWeight.Bold
                        bottomMargin: 8
                    }

                    Button {
                        text: "\u91cd\u542f\u8bbe\u7f6e / Hub / \u6d4f\u89c8\u5668\u7acb\u5373\u751f\u6548"
                        horizontalAlignment: HorizontalAlignment.Fill
                        enabled: !tools.busy
                        onClicked: tools.restartFontApps()
                    }

                    Button {
                        text: "\u4e00\u952e\u8fd8\u539f\u539f\u5382\u9ed1\u4f53"
                        horizontalAlignment: HorizontalAlignment.Fill
                        topMargin: 10
                        enabled: !tools.busy && (tools.fontActive || tools.fontCanRestore)
                        onClicked: restoreConfirm.show()
                    }
                }
            }

            // 4. Scope & Compatibility Tip Card
            Container {
                horizontalAlignment: HorizontalAlignment.Fill
                topMargin: 14
                background: Color.create("#DCDAD0")
                leftPadding: 2
                rightPadding: 2
                topPadding: 2
                bottomPadding: 2

                Container {
                    horizontalAlignment: HorizontalAlignment.Fill
                    background: Color.create("#EFEBE1")
                    leftPadding: 16
                    rightPadding: 16
                    topPadding: 12
                    bottomPadding: 12
                    layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                    Label {
                        text: "\u4f7f\u7528\u8bf4\u660e\u4e0e\u8986\u76d6\u8303\u56f4"
                        textStyle.color: Color.create("#1C201D")
                        textStyle.fontSize: FontSize.XSmall
                        textStyle.fontWeight: FontWeight.Bold
                        bottomMargin: 4
                    }
                    Label {
                        text: "1. \u4ec5\u652f\u6301\u5355\u4e2a TrueType (.ttf) \u5b57\u4f53\uff08\u6682\u4e0d\u652f\u6301 .ttc \u5408\u96c6\u4e0e .otf\uff09\u3002\u5bfc\u5165\u65f6\u4f1a\u81ea\u52a8\u6821\u9a8c\u5b8c\u6574\u6027\u3001\u5bf9\u9f50\u5185\u90e8\u540d\u79f0\u8868\u5e76\u5b58\u653e\u5230\u5168\u5c40\u53ef\u8bfb\u76ee\u5f55\uff0c\u4e0d\u4fee\u6539\u7cfb\u7edf\u53ea\u8bfb\u5206\u533a\u3002\n2. \u8986\u76d6\u8303\u56f4\uff1a\u539f\u751f Cascades \u5e94\u7528\uff08\u8bbe\u7f6e/\u65e5\u5386/\u672c\u5de5\u5177\u7b49\uff09\u3001BlackBerry Hub\u3001\u81ea\u5e26\u6d4f\u89c8\u5668\u4e0e BB-Chromium \u7684\u5e38\u89c4\u53ca\u7c97\u4f53\u4e2d\u6587\uff0c\u91cd\u542f\u624b\u673a\u540e\u81ea\u52a8\u4fdd\u6301\u3002\n3. \u8fb9\u754c\u8bf4\u660e\uff1a\u4e3b\u5c4f\u56fe\u6807\u6587\u5b57\u3001\u9876\u90e8\u72b6\u6001\u680f\u4e0e\u9501\u5c4f\u7531\u7cfb\u7edf\u684c\u9762\u65e9\u671f\u9501\u5b9a\uff0c\u4fdd\u6301\u539f\u5382\u9ed1\u4f53\u4e0d\u53d8\u4ee5\u786e\u4fdd\u684c\u9762\u7a33\u5b9a\u3002"
                        multiline: true
                        textFormat: TextFormat.Plain
                        textStyle.color: Color.create("#555B55")
                        textStyle.fontSize: FontSize.XXSmall
                    }
                }
            }
        }
    }

    attachedObjects: [
        ComponentDefinition {
            id: optionDef
            Option {}
        },
        SystemDialog {
            id: restoreConfirm
            title: "\u786e\u8ba4\u8fd8\u539f\u539f\u5382\u9ed1\u4f53\uff1f"
            body: "\u5c06\u7acb\u5373\u79fb\u9664\u81ea\u5b9a\u4e49\u5b57\u4f53\u6302\u8f7d\u3001\u6e05\u7406\u5f00\u673a\u81ea\u542f\u4e0e\u6d4f\u89c8\u5668\u5b57\u4f53\u7f13\u5b58\uff0c\u5e76\u91ca\u653e\u5df2\u5bfc\u5165\u5b57\u4f53\u6587\u4ef6\u3002"
            confirmButton.label: "\u786e\u8ba4\u8fd8\u539f"
            cancelButton.label: "\u53d6\u6d88"
            onFinished: {
                if (result == SystemUiResult.ConfirmButtonSelection) {
                    tools.restoreFont()
                }
            }
        }
    ]

    onCreationCompleted: {
        tools.fontChanged.connect(fontRoot.syncCandidateBox)
        fontRoot.syncCandidateBox()
    }
}
