import bb.cascades 1.4

Page {
    id: emailRoot

    property bool isCustomPreset: presetBox.selectedOption ? (presetBox.selectedOption.value === "custom") : false

    function clearSecret() {
        passField.text = ""
    }

    function submitEmail() {
        var useAdvanced = (emailRoot.isCustomPreset || advancedServers.checked)
        tools.addEmail(
            presetBox.selectedIndex,
            useAdvanced ? protocolBox.selectedIndex : 0,
            emailField.text,
            passField.text,
            nameField.text,
            useAdvanced ? incomingField.text : "",
            useAdvanced ? smtpField.text : ""
        )
    }

    function cleanup() {
        tools.emailAdded.disconnect(emailRoot.clearSecret)
    }

    titleBar: TitleBar {
        title: "\u7cfb\u7edf\u90ae\u7bb1"
    }

    actions: [
        ActionItem {
            title: "\u6dfb\u52a0\u5230 Hub"
            imageSource: "asset:///icons/ic_add.png"
            ActionBar.placement: ActionBarPlacement.OnBar
            enabled: !tools.busy
            onTriggered: emailRoot.submitEmail()
        },
        ActionItem {
            title: "\u5237\u65b0\u5217\u8868"
            imageSource: "asset:///icons/ic_refresh.png"
            ActionBar.placement: ActionBarPlacement.OnBar
            enabled: !tools.busy
            shortcuts: [ Shortcut { key: "R" } ]
            onTriggered: tools.refreshEmail()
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

            // 1. Existing System Hub Mailboxes Card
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
                        background: Color.create("#236542")
                    }

                    Container {
                        layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                        leftPadding: 14
                        rightPadding: 12
                        topPadding: 14
                        bottomPadding: 14
                        layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                        Label {
                            text: tools.emailStatusText
                            multiline: true
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#1C201D")
                            textStyle.fontSize: FontSize.Medium
                            textStyle.fontWeight: FontWeight.Bold
                        }

                        Label {
                            text: tools.emailAccountsText.length > 0
                                  ? tools.emailAccountsText
                                  : "\u5728\u4e0b\u65b9\u586b\u5199\u90ae\u7bb1\u4e0e\u6388\u6743\u7801\uff0c\u6dfb\u52a0\u540e\u5373\u53ef\u76f4\u63a5\u5728 BlackBerry Hub \u6536\u53d1\u90ae\u4ef6\u3002"
                            multiline: true
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#555B55")
                            textStyle.fontSize: FontSize.XSmall
                            topMargin: 6
                        }

                        Label {
                            visible: tools.emailNotice.length > 0
                            text: tools.emailNotice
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

            // 2. Add Mailbox Card (clean 3-field flow for mainstream mailboxes)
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
                        text: "\u6dfb\u52a0\u65b0\u90ae\u7bb1"
                        textStyle.color: Color.create("#9E4B2E")
                        textStyle.fontSize: FontSize.XXSmall
                        textStyle.fontWeight: FontWeight.Bold
                        bottomMargin: 8
                    }

                    DropDown {
                        id: presetBox
                        title: "\u90ae\u7bb1\u7c7b\u578b"
                        enabled: !tools.busy
                        Option { text: "\u81ea\u52a8\u8bc6\u522b\uff08\u63a8\u8350\uff09"; value: "auto"; selected: true }
                        Option { text: "QQ / Foxmail"; value: "qq" }
                        Option { text: "163 / VIP163 / 188 \u90ae\u7bb1"; value: "163" }
                        Option { text: "126 / VIP126 \u90ae\u7bb1"; value: "126" }
                        Option { text: "Yeah \u90ae\u7bb1"; value: "yeah" }
                        Option { text: "\u65b0\u6d6a\u90ae\u7bb1 (sina.com / .cn)"; value: "sina" }
                        Option { text: "\u963f\u91cc\u4e91\u90ae\u7bb1"; value: "aliyun" }
                        Option { text: "139 \u90ae\u7bb1\uff08\u4e2d\u56fd\u79fb\u52a8\uff09"; value: "139" }
                        Option { text: "189 \u90ae\u7bb1\uff08\u4e2d\u56fd\u7535\u4fe1\uff09"; value: "189" }
                        Option { text: "\u641c\u72d0\u90ae\u7bb1"; value: "sohu" }
                        Option { text: "iCloud \u90ae\u7bb1\uff08\u5e94\u7528\u4e13\u7528\u5bc6\u7801\uff09"; value: "icloud" }
                        Option { text: "Gmail\uff08\u9700\u4ee3\u7406 + \u5e94\u7528\u5bc6\u7801\uff09"; value: "gmail" }
                        Option { text: "\u817e\u8baf\u4f01\u4e1a\u90ae\uff08\u81ea\u5b9a\u4e49\u57df\u540d\uff09"; value: "exmail_qq" }
                        Option { text: "\u963f\u91cc\u4f01\u4e1a\u90ae\uff08\u81ea\u5b9a\u4e49\u57df\u540d\uff09"; value: "qiye_aliyun" }
                        Option { text: "\u7f51\u6613\u4f01\u4e1a\u90ae\uff08\u81ea\u5b9a\u4e49\u57df\u540d\uff09"; value: "qiye_163" }
                        Option { text: "\u5176\u4ed6\u81ea\u5b9a\u4e49\u90ae\u7bb1"; value: "custom" }
                    }

                    TextField {
                        id: emailField
                        hintText: "\u90ae\u7bb1\u5730\u5740\uff0c\u4f8b\u5982 you@qq.com"
                        inputMode: TextFieldInputMode.EmailAddress
                        enabled: !tools.busy
                        topMargin: 10
                    }

                    TextField {
                        id: passField
                        hintText: "IMAP \u6388\u6743\u7801\u6216\u5e94\u7528\u5bc6\u7801\uff08\u7528\u5b8c\u5373\u6e05\uff0c\u4e0d\u5199\u65e5\u5fd7\uff09"
                        inputMode: TextFieldInputMode.Password
                        enabled: !tools.busy
                        topMargin: 10
                    }

                    TextField {
                        id: nameField
                        hintText: "\u53d1\u4ef6\u4eba\u79f0\u547c\uff08\u9009\u586b\uff09"
                        enabled: !tools.busy
                        topMargin: 10
                    }

                    CheckBox {
                        id: advancedServers
                        visible: !emailRoot.isCustomPreset
                        text: "\u624b\u52a8\u8bbe\u7f6e\u6536\u53d1\u670d\u52a1\u5668\uff08\u9009\u586b\uff09"
                        enabled: !tools.busy
                        topMargin: 12
                    }

                    Container {
                        visible: emailRoot.isCustomPreset || advancedServers.checked
                        horizontalAlignment: HorizontalAlignment.Fill
                        topPadding: 8
                        layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                        DropDown {
                            id: protocolBox
                            title: "\u6536\u4fe1\u534f\u8bae"
                            enabled: !tools.busy
                            Option { text: "IMAP\uff08\u63a8\u8350\uff0c\u540c\u6b65\u5df2\u53d1\u9001\u4e0e\u8349\u7a3f\uff09"; value: "imap"; selected: true }
                            Option { text: "POP"; value: "pop" }
                        }

                        TextField {
                            id: incomingField
                            hintText: "\u6536\u4fe1\u670d\u52a1\u5668\uff0c\u5982 imap.example.com \u6216 host:993"
                            inputMode: TextFieldInputMode.Url
                            enabled: !tools.busy
                            topMargin: 10
                        }

                        TextField {
                            id: smtpField
                            hintText: "\u53d1\u4fe1 SMTP \u670d\u52a1\u5668\uff0c\u5982 smtp.example.com \u6216 host:587"
                            inputMode: TextFieldInputMode.Url
                            enabled: !tools.busy
                            topMargin: 10
                        }
                    }

                    Button {
                        text: "\u6dfb\u52a0\u5230\u7cfb\u7edf Hub"
                        horizontalAlignment: HorizontalAlignment.Fill
                        topMargin: 16
                        enabled: !tools.busy
                        onClicked: emailRoot.submitEmail()
                    }
                }
            }

            // 3. Friendly Usage & Privacy Tip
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
                        text: "\u586b\u5199\u63d0\u793a"
                        textStyle.color: Color.create("#1C201D")
                        textStyle.fontSize: FontSize.XSmall
                        textStyle.fontWeight: FontWeight.Bold
                        bottomMargin: 4
                    }
                    Label {
                        text: "\u4e3b\u6d41\u90ae\u7bb1\uff08QQ / 163 / 126 / Yeah / \u65b0\u6d6a / \u963f\u91cc\u4e91 / 139 / 189 / \u641c\u72d0 / iCloud / Gmail \u53ca\u817e\u8baf\u3001\u963f\u91cc\u3001\u7f51\u6613\u4f01\u4e1a\u90ae\uff09\u8bf7\u5148\u5728\u7f51\u9875\u7aef\u5f00\u542f IMAP\uff0c\u5e76\u586b\u5199\u201c\u6388\u6743\u7801/\u5e94\u7528\u4e13\u7528\u5bc6\u7801\u201d\uff08\u975e\u767b\u5f55\u5bc6\u7801\uff09\u3002\u81ea\u5b9a\u4e49\u90ae\u7bb1\u652f\u6301 host:\u7aef\u53e3\uff08\u5982 :587 \u81ea\u52a8 STARTTLS\uff09\u3002\u8d26\u53f7\u76f4\u63a5\u5199\u5165\u7cfb\u7edf Hub\uff0c\u624b\u673a\u76f4\u8fde\u90ae\u4ef6\u670d\u52a1\u5668\uff0c\u4e0d\u7ecf\u8fc7\u4efb\u4f55\u4e2d\u8f6c\u3002"
                        multiline: true
                        textFormat: TextFormat.Plain
                        textStyle.color: Color.create("#555B55")
                        textStyle.fontSize: FontSize.XXSmall
                    }
                }
            }
        }
    }

    onCreationCompleted: {
        tools.clearEmailNotice()
        tools.emailAdded.connect(emailRoot.clearSecret)
    }
}
