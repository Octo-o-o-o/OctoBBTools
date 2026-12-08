import bb.cascades 1.4

Page {
    id: aboutPage
    objectName: "aboutPage"
    property variant appNavigation
    property bool coffeeExpanded: false
    property string provider: "alipay"
    property string amount: "custom"
    property bool populatingLang: false

    function t(key) {
        var _r = i18n.revision
        return i18n.tr(key)
    }

    function t1(key, a0) {
        var _r = i18n.revision
        return i18n.tr1(key, String(a0))
    }

    function rebuildLanguageOptions() {
        populatingLang = true
        langDrop.removeAll()
        var langs = i18n.availableLanguages
        var sel = 0
        for (var i = 0; i < langs.length; i++) {
            var opt = langOptionDef.createObject(langDrop)
            opt.text = langs[i].name
            opt.value = langs[i].code
            langDrop.add(opt)
            if (langs[i].code === i18n.language) {
                sel = i
            }
        }
        langDrop.selectedIndex = sel
        populatingLang = false
    }

    function cleanup() {
        i18n.languageChanged.disconnect(aboutPage.rebuildLanguageOptions)
    }

    attachedObjects: [
        ComponentDefinition {
            id: langOptionDef
            Option {
                text: ""
                value: ""
            }
        }
    ]

    onCreationCompleted: {
        support.reset()
        i18n.languageChanged.connect(aboutPage.rebuildLanguageOptions)
        aboutPage.rebuildLanguageOptions()
    }

    titleBar: TitleBar {
        title: "OctoLab"
        acceptAction: ActionItem {
            title: aboutPage.t("btn_close")
            onTriggered: if (aboutPage.appNavigation) aboutPage.appNavigation.pop()
        }
    }

    ScrollView {
        horizontalAlignment: HorizontalAlignment.Fill
        verticalAlignment: VerticalAlignment.Fill
        scrollViewProperties.scrollMode: ScrollMode.Vertical

        Container {
            horizontalAlignment: HorizontalAlignment.Fill
            background: Color.create("#F6F3EC")
            leftPadding: 24
            rightPadding: 24
            topPadding: 26
            bottomPadding: 36
            layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

            // Brand Lockup
            Container {
                layout: StackLayout { orientation: LayoutOrientation.LeftToRight }
                ImageView {
                    imageSource: "asset:///brand-mark.png"
                    scalingMethod: ScalingMethod.AspectFit
                    preferredWidth: ui.du(5.2)
                    preferredHeight: ui.du(5.2)
                    verticalAlignment: VerticalAlignment.Center
                }
                Container {
                    leftPadding: 14
                    verticalAlignment: VerticalAlignment.Center
                    layout: StackLayout { orientation: LayoutOrientation.TopToBottom }
                    Label {
                        text: aboutPage.t("about_brand_title")
                        textStyle.fontSize: FontSize.XSmall
                        textStyle.fontWeight: FontWeight.Bold
                        textStyle.color: Color.create("#9E4B2E")
                        bottomMargin: 0
                    }
                    Label {
                        text: aboutPage.t("about_license_pill")
                        textStyle.fontSize: FontSize.XXSmall
                        textStyle.color: Color.create("#555B55")
                        topMargin: 2
                    }
                }
            }

            // Editorial Title & Story (mirrors BB10 VoLTE OctoLab voice)
            Label {
                topMargin: 22
                text: aboutPage.t("about_tagline")
                multiline: true
                textStyle.fontSize: FontSize.XXLarge
                textStyle.fontWeight: FontWeight.W500
                textStyle.color: Color.create("#1C201D")
                textFormat: TextFormat.Plain
            }

            Label {
                topMargin: 8
                text: aboutPage.t("about_desc")
                multiline: true
                textStyle.color: Color.create("#555B55")
                textStyle.fontSize: FontSize.Small
                textFormat: TextFormat.Plain
            }

            // Clear Open-Source & PolyForm Noncommercial Notice Card
            Container {
                horizontalAlignment: HorizontalAlignment.Fill
                topMargin: 18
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
                        background: Color.create("#B76546")
                    }

                    Container {
                        layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                        leftPadding: 14
                        rightPadding: 14
                        topPadding: 12
                        bottomPadding: 12
                        layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                        Label {
                            text: aboutPage.t("about_open_source_title")
                            textStyle.color: Color.create("#1C201D")
                            textStyle.fontSize: FontSize.XSmall
                            textStyle.fontWeight: FontWeight.Bold
                            bottomMargin: 4
                        }
                        Label {
                            text: aboutPage.t("about_open_source_body")
                            multiline: true
                            textFormat: TextFormat.Plain
                            textStyle.color: Color.create("#555B55")
                            textStyle.fontSize: FontSize.XSmall
                        }
                    }
                }
            }

            // Official Links
            Container {
                horizontalAlignment: HorizontalAlignment.Fill
                topMargin: 18
                layout: StackLayout { orientation: LayoutOrientation.LeftToRight }
                Button {
                    text: aboutPage.t("about_btn_site")
                    layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                    enabled: !support.opening
                    onClicked: support.openLink("website")
                }
                Button {
                    text: aboutPage.t("about_btn_github")
                    layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                    enabled: !support.opening
                    onClicked: support.openLink("github")
                }
            }

            Button {
                topMargin: 8
                text: aboutPage.t("about_btn_studio")
                horizontalAlignment: HorizontalAlignment.Fill
                enabled: !support.opening
                onClicked: support.openLink("studio")
            }

            // Link Opening Feedback & Copy Fallback
            Container {
                visible: support.message.length > 0
                horizontalAlignment: HorizontalAlignment.Fill
                topPadding: 10
                layout: StackLayout { orientation: LayoutOrientation.TopToBottom }
                Label {
                    text: support.message
                    multiline: true
                    textStyle.fontSize: FontSize.XSmall
                    textStyle.color: Color.create("#555B55")
                    textFormat: TextFormat.Plain
                }
                Label {
                    text: support.lastLink
                    multiline: true
                    textStyle.fontSize: FontSize.XSmall
                    textStyle.color: Color.create("#9E4B2E")
                    textFormat: TextFormat.Plain
                }
                Button {
                    text: aboutPage.t("about_copy_link")
                    topMargin: 6
                    enabled: !support.opening
                    onClicked: support.copyLink()
                }
            }

            DropDown {
                id: langDrop
                title: aboutPage.t("lang_title")
                topMargin: 18
                onSelectedOptionChanged: {
                    if (!aboutPage.populatingLang && selectedOption && selectedOption.value !== i18n.language) {
                        i18n.setLanguage(selectedOption.value)
                    }
                }
            }

            Divider { topMargin: 24; bottomMargin: 18 }

            // Voluntary Token Sponsor / Payment QR Section
            Button {
                text: aboutPage.coffeeExpanded ? aboutPage.t("about_coffee_collapse") : aboutPage.t("about_coffee_expand")
                horizontalAlignment: HorizontalAlignment.Fill
                onClicked: aboutPage.coffeeExpanded = !aboutPage.coffeeExpanded
            }

            Label {
                topMargin: 8
                text: aboutPage.t("about_coffee_desc")
                multiline: true
                textStyle.fontSize: FontSize.XSmall
                textStyle.color: Color.create("#555B55")
                textFormat: TextFormat.Plain
            }

            Container {
                visible: aboutPage.coffeeExpanded
                horizontalAlignment: HorizontalAlignment.Fill
                topMargin: 14
                background: Color.create("#DCDAD0")
                leftPadding: 2
                rightPadding: 2
                topPadding: 2
                bottomPadding: 2

                Container {
                    horizontalAlignment: HorizontalAlignment.Fill
                    leftPadding: 20
                    rightPadding: 20
                    topPadding: 20
                    bottomPadding: 24
                    background: Color.create("#FFFDFA")
                    layout: StackLayout { orientation: LayoutOrientation.TopToBottom }

                    SegmentedControl {
                        options: [
                            Option { text: aboutPage.t("about_pay_alipay"); value: "alipay"; selected: true },
                            Option { text: aboutPage.t("about_pay_wechat"); value: "wechat" }
                        ]
                        onSelectedOptionChanged: {
                            if (selectedOption) aboutPage.provider = selectedOption.value
                        }
                    }

                    DropDown {
                        title: aboutPage.t("about_amount_title")
                        topMargin: 10
                        options: [
                            Option { text: aboutPage.t("about_amount_custom"); value: "custom"; selected: true },
                            Option { text: "CNY 9.90"; value: "9_90" },
                            Option { text: "CNY 19.90"; value: "19_90" },
                            Option { text: "CNY 29.90"; value: "29_90" }
                        ]
                        onSelectedOptionChanged: {
                            if (selectedOption) aboutPage.amount = selectedOption.value
                        }
                    }

                    ImageView {
                        topMargin: 22
                        bottomMargin: 14
                        imageSource: "asset:///support/" + aboutPage.provider + "-" + aboutPage.amount + ".png"
                        scalingMethod: ScalingMethod.AspectFit
                        preferredWidth: ui.du(34)
                        preferredHeight: ui.du(34)
                        minWidth: ui.du(34)
                        minHeight: ui.du(34)
                        maxWidth: ui.du(34)
                        maxHeight: ui.du(34)
                        horizontalAlignment: HorizontalAlignment.Center
                        accessibility.name: aboutPage.t("about_qr_a11y")
                    }

                    Label {
                        text: aboutPage.amount === "custom"
                              ? aboutPage.t("about_qr_hint_custom")
                              : aboutPage.t("about_qr_hint_fixed")
                        multiline: true
                        textStyle.fontSize: FontSize.XSmall
                        textStyle.color: Color.create("#555B55")
                        textFormat: TextFormat.Plain
                    }
                }
            }

            Label {
                topMargin: 24
                text: aboutPage.t1("about_footer", tools.appVersion)
                textStyle.fontSize: FontSize.XXSmall
                textStyle.color: Color.create("#757C74")
                textFormat: TextFormat.Plain
            }
        }
    }
}
