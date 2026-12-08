import bb.cascades 1.4

Page {
    id: emailRoot

    property bool isCustomPreset: presetBox.selectedOption ? (presetBox.selectedOption.value === "custom") : false
    property bool populatingPresets: false

    function t(key) {
        var _r = i18n.revision
        return i18n.tr(key)
    }

    function rebuildPresets() {
        populatingPresets = true
        var prev = presetBox.selectedOption ? presetBox.selectedOption.value : "auto"
        var ids = (i18n.effectiveLanguage === "zh")
            ? ["auto", "qq", "163", "126", "yeah", "sina", "aliyun", "139", "189", "sohu", "icloud", "gmail", "exmail_qq", "qiye_aliyun", "qiye_163", "custom"]
            : ["auto", "gmail", "icloud", "custom", "qq", "163", "126", "yeah", "sina", "aliyun", "139", "189", "sohu", "exmail_qq", "qiye_aliyun", "qiye_163"]
        presetBox.removeAll()
        var sel = 0
        for (var i = 0; i < ids.length; i++) {
            var opt = presetOptionDef.createObject(presetBox)
            opt.text = i18n.tr("email_preset_" + ids[i])
            opt.value = ids[i]
            presetBox.add(opt)
            if (ids[i] === prev) sel = i
        }
        presetBox.selectedIndex = sel
        emailRoot.isCustomPreset = (ids[sel] === "custom")
        populatingPresets = false
    }

    function clearSecret() {
        passField.text = ""
    }

    function submitEmail() {
        var useAdvanced = (emailRoot.isCustomPreset || advancedServers.checked)
        var pid = presetBox.selectedOption ? presetBox.selectedOption.value : "auto"
        tools.addEmail(
            pid,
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
        i18n.languageChanged.disconnect(emailRoot.rebuildPresets)
    }

    titleBar: TitleBar {
        title: emailRoot.t("email_page_title")
    }

    actions: [
        ActionItem {
            title: emailRoot.t("email_action_add")
            imageSource: "asset:///icons/ic_add.png"
            ActionBar.placement: ActionBarPlacement.OnBar
            enabled: !tools.busy
            onTriggered: emailRoot.submitEmail()
        },
        ActionItem {
            title: emailRoot.t("btn_refresh")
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
                                  : emailRoot.t("email_intro_body")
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
                        text: emailRoot.t("email_card_add")
                        textStyle.color: Color.create("#9E4B2E")
                        textStyle.fontSize: FontSize.XXSmall
                        textStyle.fontWeight: FontWeight.Bold
                        bottomMargin: 8
                    }

                    DropDown {
                        id: presetBox
                        title: emailRoot.t("email_preset_title")
                        enabled: !tools.busy
                        onSelectedOptionChanged: {
                            if (!emailRoot.populatingPresets && selectedOption) {
                                emailRoot.isCustomPreset = (selectedOption.value === "custom")
                            }
                        }
                    }

                    TextField {
                        id: emailField
                        hintText: emailRoot.t("email_hint_addr")
                        inputMode: TextFieldInputMode.EmailAddress
                        enabled: !tools.busy
                        topMargin: 10
                    }

                    TextField {
                        id: passField
                        hintText: emailRoot.t("email_hint_pass")
                        inputMode: TextFieldInputMode.Password
                        enabled: !tools.busy
                        topMargin: 10
                    }

                    TextField {
                        id: nameField
                        hintText: emailRoot.t("email_hint_name")
                        enabled: !tools.busy
                        topMargin: 10
                    }

                    CheckBox {
                        id: advancedServers
                        visible: !emailRoot.isCustomPreset
                        text: emailRoot.t("email_manual_servers")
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
                            title: emailRoot.t("email_protocol_title")
                            enabled: !tools.busy
                            Option { text: emailRoot.t("email_proto_imap"); value: "imap"; selected: true }
                            Option { text: emailRoot.t("email_proto_pop"); value: "pop" }
                        }

                        TextField {
                            id: incomingField
                            hintText: emailRoot.t("email_hint_incoming")
                            inputMode: TextFieldInputMode.Url
                            enabled: !tools.busy
                            topMargin: 10
                        }

                        TextField {
                            id: smtpField
                            hintText: emailRoot.t("email_hint_smtp")
                            inputMode: TextFieldInputMode.Url
                            enabled: !tools.busy
                            topMargin: 10
                        }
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
                        text: emailRoot.t("email_tips_title")
                        textStyle.color: Color.create("#1C201D")
                        textStyle.fontSize: FontSize.XSmall
                        textStyle.fontWeight: FontWeight.Bold
                        bottomMargin: 4
                    }
                    Label {
                        text: emailRoot.t("email_tips_body")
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
            id: presetOptionDef
            Option {
                text: ""
                value: ""
            }
        }
    ]

    onCreationCompleted: {
        tools.clearEmailNotice()
        tools.emailAdded.connect(emailRoot.clearSecret)
        i18n.languageChanged.connect(emailRoot.rebuildPresets)
        emailRoot.rebuildPresets()
    }
}
