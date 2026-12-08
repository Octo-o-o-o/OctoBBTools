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

    function t(key) {
        var _r = i18n.revision
        return i18n.tr(key)
    }

    function t1(key, a0) {
        var _r = i18n.revision
        return i18n.tr1(key, String(a0))
    }

    function cleanup() {
        tools.fontChanged.disconnect(fontRoot.syncCandidateBox)
    }

    titleBar: TitleBar {
        title: fontRoot.t("font_page_title")
    }

    actions: [
        ActionItem {
            title: fontRoot.t("btn_refresh")
            imageSource: "asset:///icons/ic_refresh.png"
            ActionBar.placement: ActionBarPlacement.OnBar
            enabled: !tools.busy
            shortcuts: [ Shortcut { key: "R" } ]
            onTriggered: tools.refreshFont()
        },
        ActionItem {
            title: fontRoot.t("font_action_restart_apps")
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
                        text: fontRoot.t("font_card_select")
                        textStyle.color: Color.create("#9E4B2E")
                        textStyle.fontSize: FontSize.XXSmall
                        textStyle.fontWeight: FontWeight.Bold
                        bottomMargin: 8
                    }

                    DropDown {
                        id: candidateBox
                        visible: tools.fontCandidates.length > 0
                        title: fontRoot.t("font_quick_pick")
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
                        text: fontRoot.t("font_none_found")
                        multiline: true
                        textFormat: TextFormat.Plain
                        textStyle.color: Color.create("#555B55")
                        textStyle.fontSize: FontSize.XSmall
                        bottomMargin: 6
                    }

                    Button {
                        text: fontRoot.t("font_pick_regular_btn")
                        horizontalAlignment: HorizontalAlignment.Fill
                        topMargin: 10
                        enabled: !tools.busy
                        onClicked: tools.pickFontFile(false)
                    }

                    Label {
                        visible: tools.fontRegularPath.length > 0
                        text: fontRoot.t1("font_picked_regular", fontRoot.formatShortPath(tools.fontRegularPath))
                        multiline: true
                        textFormat: TextFormat.Plain
                        textStyle.color: Color.create("#236542")
                        textStyle.fontSize: FontSize.XXSmall
                        textStyle.fontWeight: FontWeight.W500
                        topMargin: 8
                    }

                    CheckBox {
                        id: separateBoldCheck
                        text: fontRoot.t("font_separate_bold_check")
                        enabled: !tools.busy
                        topMargin: 12
                    }

                    Container {
                        visible: separateBoldCheck.checked
                        horizontalAlignment: HorizontalAlignment.Fill
                        topPadding: 8
                        layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                        Button {
                            text: fontRoot.t("font_pick_bold_btn")
                            horizontalAlignment: HorizontalAlignment.Fill
                            enabled: !tools.busy
                            onClicked: tools.pickFontFile(true)
                        }

                        Label {
                            visible: tools.fontBoldPath.length > 0
                            text: fontRoot.t1("font_picked_bold", fontRoot.formatShortPath(tools.fontBoldPath))
                            multiline: true
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#236542")
                            textStyle.fontSize: FontSize.XXSmall
                            textStyle.fontWeight: FontWeight.W500
                            topMargin: 6
                        }

                        Label {
                            text: fontRoot.t("font_single_font_hint")
                            multiline: true
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#555B55")
                            textStyle.fontSize: FontSize.XXSmall
                            topMargin: 6
                        }
                    }

                    Button {
                        text: fontRoot.t("font_apply_btn")
                        horizontalAlignment: HorizontalAlignment.Fill
                        topMargin: 16
                        enabled: !tools.busy && tools.fontRegularPath.length > 0
                        onClicked: tools.applyFont(separateBoldCheck.checked)
                    }

                    Button {
                        text: fontRoot.t("font_restore_btn")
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
                        text: fontRoot.t("font_tips_title")
                        textStyle.color: Color.create("#1C201D")
                        textStyle.fontSize: FontSize.XSmall
                        textStyle.fontWeight: FontWeight.Bold
                        bottomMargin: 4
                    }
                    Label {
                        text: fontRoot.t("font_tips_body")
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
            title: fontRoot.t("font_restore_confirm_title")
            body: fontRoot.t("font_restore_confirm_body")
            confirmButton.label: fontRoot.t("font_restore_confirm_ok")
            cancelButton.label: fontRoot.t("btn_cancel")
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
