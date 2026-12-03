import bb.cascades 1.4

Page {
    id: voiceRoot

    function fillForm() {
        provider.selectedIndex = voice.providerIndex
        endpointField.text = voice.endpoint
        languageField.text = voice.language
        modelField.text = voice.model
        keyField.text = ""
    }

    function onServiceUpdated() {
        voice.reload()
    }

    function submitSave() {
        var idx = provider.selectedIndex
        var key = (idx > 0) ? keyField.text : ""
        var ep = (idx >= 2) ? endpointField.text : ""
        var mdl = (idx === 3) ? modelField.text : "whisper-1"
        voice.save(idx, key, ep, languageField.text, mdl)
    }

    function cleanup() {
        voice.loaded.disconnect(voiceRoot.fillForm)
        tools.voiceServiceUpdated.disconnect(voiceRoot.onServiceUpdated)
    }

    titleBar: TitleBar {
        title: "\u8bed\u97f3\u8f93\u5165"
    }

    actions: [
        ActionItem {
            title: "\u4fdd\u5b58\u8bbe\u7f6e"
            imageSource: "asset:///icons/ic_save.png"
            ActionBar.placement: ActionBarPlacement.OnBar
            enabled: !voice.busy && !tools.busy
            shortcuts: [ Shortcut { key: "S" } ]
            onTriggered: voiceRoot.submitSave()
        },
        ActionItem {
            title: "\u91cd\u542f\u670d\u52a1"
            imageSource: "asset:///icons/ic_restart.png"
            ActionBar.placement: ActionBarPlacement.OnBar
            enabled: !voice.busy && !tools.busy
            onTriggered: tools.installVoice()
        },
        ActionItem {
            title: "\u5237\u65b0"
            imageSource: "asset:///icons/ic_refresh.png"
            enabled: !voice.busy && !tools.busy
            shortcuts: [ Shortcut { key: "R" } ]
            onTriggered: voice.reload()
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

            // 1. Live Service Status Card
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
                        background: voice.gatewayUp ? Color.create("#236542") : Color.create("#B76546")
                    }

                    Container {
                        layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                        leftPadding: 14
                        rightPadding: 12
                        topPadding: 14
                        bottomPadding: 14
                        layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                        Container {
                            horizontalAlignment: HorizontalAlignment.Fill
                            layout: StackLayout { orientation: LayoutOrientation.LeftToRight }
                            Label {
                                text: voice.statusText
                                layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                                textStyle.color: Color.create("#1C201D")
                                textStyle.fontSize: FontSize.Medium
                                textStyle.fontWeight: FontWeight.Bold
                                verticalAlignment: VerticalAlignment.Center
                                bottomMargin: 0
                            }
                            Label {
                                text: voice.gatewayUp ? "\u8fd0\u884c\u4e2d" : "\u672a\u542f\u52a8"
                                textStyle.color: voice.gatewayUp ? Color.create("#236542") : Color.create("#9E4B2E")
                                textStyle.fontSize: FontSize.XXSmall
                                textStyle.fontWeight: FontWeight.Bold
                                verticalAlignment: VerticalAlignment.Center
                                bottomMargin: 0
                            }
                        }

                        Label {
                            text: voice.keyHint
                            multiline: true
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#555B55")
                            textStyle.fontSize: FontSize.XSmall
                            topMargin: 4
                        }

                        Label {
                            visible: voice.notice.length > 0
                            text: voice.notice
                            multiline: true
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#9E4B2E")
                            textStyle.fontSize: FontSize.XSmall
                            textStyle.fontWeight: FontWeight.W500
                            topMargin: 6
                        }
                    }

                    ActivityIndicator {
                        visible: voice.busy || tools.busy
                        running: visible
                        preferredWidth: ui.du(4.5)
                        preferredHeight: ui.du(4.5)
                        rightMargin: ui.du(1.2)
                        verticalAlignment: VerticalAlignment.Center
                    }
                }
            }

            // 2. Engine Configuration Card (hides irrelevant fields when using free Edge)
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
                        text: "\u8bc6\u522b\u5f15\u64ce"
                        textStyle.color: Color.create("#9E4B2E")
                        textStyle.fontSize: FontSize.XXSmall
                        textStyle.fontWeight: FontWeight.Bold
                        bottomMargin: 8
                    }

                    DropDown {
                        id: provider
                        title: "\u9009\u62e9\u5f15\u64ce"
                        enabled: !voice.busy && !tools.busy
                        Option { text: "Edge\uff08\u514d\u8d39\u514d\u914d\u7f6e\uff0c\u63a8\u8350\uff09"; value: "edge"; selected: true }
                        Option { text: "DeepSeek \u8bed\u97f3\u8bc6\u522b"; value: "deepseek" }
                        Option { text: "\u5fae\u8f6f Azure"; value: "azure" }
                        Option { text: "\u81ea\u5b9a\u4e49 OpenAI \u517c\u5bb9\u63a5\u53e3"; value: "custom" }
                    }

                    TextField {
                        id: keyField
                        visible: provider.selectedIndex > 0
                        hintText: "API Key\uff08\u7559\u7a7a\u5219\u4fdd\u7559\u5df2\u4fdd\u5b58\u7684\u5bc6\u94a5\uff09"
                        inputMode: TextFieldInputMode.Password
                        enabled: !voice.busy && !tools.busy
                        topMargin: 10
                    }

                    TextField {
                        id: endpointField
                        visible: provider.selectedIndex >= 2
                        hintText: provider.selectedIndex === 2 ? "Azure \u63a5\u53e3\u5730\u5740\u6216\u533a\u57df" : "\u81ea\u5b9a\u4e49\u63a5\u53e3\u5730\u5740\uff08https://...\uff09"
                        inputMode: TextFieldInputMode.Url
                        enabled: !voice.busy && !tools.busy
                        topMargin: 10
                    }

                    TextField {
                        id: modelField
                        visible: provider.selectedIndex === 3
                        hintText: "\u6a21\u578b\u540d\u79f0\uff08\u9ed8\u8ba4 whisper-1\uff09"
                        enabled: !voice.busy && !tools.busy
                        topMargin: 10
                    }

                    TextField {
                        id: languageField
                        hintText: "\u8bc6\u522b\u8bed\u8a00\uff08\u9ed8\u8ba4 zh-CN\uff09"
                        enabled: !voice.busy && !tools.busy
                        topMargin: 10
                    }

                    Button {
                        text: "\u4fdd\u5b58\u8bbe\u7f6e"
                        horizontalAlignment: HorizontalAlignment.Fill
                        topMargin: 16
                        enabled: !voice.busy && !tools.busy
                        onClicked: voiceRoot.submitSave()
                    }
                }
            }

            // 3. Plain-Language Usage Tip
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
                        text: "\u600e\u4e48\u4f7f\u7528"
                        textStyle.color: Color.create("#1C201D")
                        textStyle.fontSize: FontSize.XSmall
                        textStyle.fontWeight: FontWeight.Bold
                        bottomMargin: 4
                    }
                    Label {
                        text: "\u5728\u4efb\u610f\u8f93\u5165\u6846\u957f\u6309\u5b9e\u4f53\u952e\u76d8 0 \u952e\uff08Passport \u53ef\u957f\u6309\u8bed\u97f3\u952e\u6216\u70b9\u5c4f\u5e55\u9ea6\u514b\u98ce\u56fe\u6807\uff09\u8bf4\u8bdd\uff0c\u8bf4\u5b8c\u677e\u5f00\u5373\u53ef\u81ea\u52a8\u8f6c\u5199\u3002\u9ed8\u8ba4 Edge \u514d\u8d39\u4e14\u65e0\u9700\u5bc6\u94a5\uff1b\u5982\u586b\u5199\u7b2c\u4e09\u65b9\u5bc6\u94a5\uff0c\u4ec5\u4fdd\u5b58\u5728\u672c\u673a\u3002"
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
        voice.loaded.connect(voiceRoot.fillForm)
        tools.voiceServiceUpdated.connect(voiceRoot.onServiceUpdated)
        fillForm()
    }
}
