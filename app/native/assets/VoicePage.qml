import bb.cascades 1.4

Page {
    id: voiceRoot

    property bool syncingQuickLang: false

    function t(key) {
        var _r = i18n.revision
        return i18n.tr(key)
    }

    function syncQuickLang(tag) {
        syncingQuickLang = true
        var matched = 0
        for (var i = 1; i < quickLangDrop.count(); ++i) {
            if (quickLangDrop.at(i).value === tag) {
                matched = i
                break
            }
        }
        quickLangDrop.selectedIndex = matched
        syncingQuickLang = false
    }

    function fillForm() {
        provider.selectedIndex = voice.providerIndex
        endpointField.text = voice.endpoint
        languageField.text = voice.language
        modelField.text = voice.model
        keyField.text = ""
        syncQuickLang(voice.language)
    }

    function onServiceUpdated() {
        voice.reload()
    }

    function submitSave() {
        var idx = provider.selectedIndex
        var key = (idx > 0) ? keyField.text : ""
        var ep = (idx >= 2) ? endpointField.text : ""
        var mdl = (idx === 3) ? modelField.text : (idx === 4 ? "gemini-3.5-transcribe" : "whisper-1")
        voice.save(idx, key, ep, languageField.text, mdl)
    }

    function cleanup() {
        voice.loaded.disconnect(voiceRoot.fillForm)
        tools.voiceServiceUpdated.disconnect(voiceRoot.onServiceUpdated)
    }

    titleBar: TitleBar {
        title: voiceRoot.t("voice_page_title")
    }

    actions: [
        ActionItem {
            title: voiceRoot.t("voice_action_save")
            imageSource: "asset:///icons/ic_save.png"
            ActionBar.placement: ActionBarPlacement.OnBar
            enabled: !voice.busy && !tools.busy
            shortcuts: [ Shortcut { key: "S" } ]
            onTriggered: voiceRoot.submitSave()
        },
        ActionItem {
            title: voiceRoot.t("voice_action_restart")
            imageSource: "asset:///icons/ic_restart.png"
            ActionBar.placement: ActionBarPlacement.OnBar
            enabled: !voice.busy && !tools.busy
            onTriggered: tools.installVoice()
        },
        ActionItem {
            title: voiceRoot.t("btn_refresh")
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
                                text: voice.gatewayUp ? voiceRoot.t("voice_running_badge") : voiceRoot.t("voice_stopped_badge")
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
                        text: voiceRoot.t("voice_card_engine")
                        textStyle.color: Color.create("#9E4B2E")
                        textStyle.fontSize: FontSize.XXSmall
                        textStyle.fontWeight: FontWeight.Bold
                        bottomMargin: 8
                    }

                    DropDown {
                        id: provider
                        title: voiceRoot.t("voice_provider_title")
                        enabled: !voice.busy && !tools.busy
                        Option { text: voiceRoot.t("voice_opt_edge"); value: "edge"; selected: true }
                        Option { text: voiceRoot.t("voice_opt_deepseek"); value: "deepseek" }
                        Option { text: voiceRoot.t("voice_opt_azure"); value: "azure" }
                        Option { text: voiceRoot.t("voice_opt_custom"); value: "custom" }
                        Option { text: voiceRoot.t("voice_opt_gemini"); value: "gemini" }
                    }

                    TextField {
                        id: keyField
                        visible: provider.selectedIndex > 0
                        hintText: voiceRoot.t("voice_hint_apikey")
                        inputMode: TextFieldInputMode.Password
                        enabled: !voice.busy && !tools.busy
                        topMargin: 10
                    }

                    TextField {
                        id: endpointField
                        visible: provider.selectedIndex >= 2
                        hintText: provider.selectedIndex === 2 ? voiceRoot.t("voice_hint_endpoint_azure") : (provider.selectedIndex === 4 ? voiceRoot.t("voice_hint_endpoint_gemini") : voiceRoot.t("voice_hint_endpoint_custom"))
                        inputMode: TextFieldInputMode.Url
                        enabled: !voice.busy && !tools.busy
                        topMargin: 10
                    }

                    TextField {
                        id: modelField
                        visible: provider.selectedIndex === 3
                        hintText: voiceRoot.t("voice_hint_model")
                        enabled: !voice.busy && !tools.busy
                        topMargin: 10
                    }

                    DropDown {
                        id: quickLangDrop
                        title: voiceRoot.t("voice_quick_lang_title")
                        enabled: !voice.busy && !tools.busy
                        topMargin: 10
                        Option { text: voiceRoot.t("voice_quick_lang_custom"); value: "custom"; selected: true }
                        Option { text: "English (en-US)"; value: "en-US" }
                        Option { text: "Chinese (zh-CN)"; value: "zh-CN" }
                        Option { text: "Vietnamese (vi-VN)"; value: "vi-VN" }
                        Option { text: "Japanese (ja-JP)"; value: "ja-JP" }
                        Option { text: "Korean (ko-KR)"; value: "ko-KR" }
                        Option { text: "French (fr-FR)"; value: "fr-FR" }
                        Option { text: "German (de-DE)"; value: "de-DE" }
                        Option { text: "Spanish (es-ES)"; value: "es-ES" }
                        onSelectedOptionChanged: {
                            if (!voiceRoot.syncingQuickLang && selectedOption && selectedOption.value !== "custom") {
                                languageField.text = selectedOption.value
                            }
                        }
                    }

                    TextField {
                        id: languageField
                        hintText: voiceRoot.t("voice_hint_language")
                        enabled: !voice.busy && !tools.busy
                        topMargin: 10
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
                        text: voiceRoot.t("voice_how_to_title")
                        textStyle.color: Color.create("#1C201D")
                        textStyle.fontSize: FontSize.XSmall
                        textStyle.fontWeight: FontWeight.Bold
                        bottomMargin: 4
                    }
                    Label {
                        text: voiceRoot.t("voice_how_to_body")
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
