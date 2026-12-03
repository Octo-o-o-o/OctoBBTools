import bb.cascades 1.4

Page {
    id: aboutPage
    objectName: "aboutPage"
    property variant appNavigation
    property bool coffeeExpanded: false
    property string provider: "alipay"
    property string amount: "custom"

    onCreationCompleted: support.reset()

    titleBar: TitleBar {
        title: "OctoLab"
        acceptAction: ActionItem {
            title: "\u5173\u95ed"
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
                        text: "OCTOLAB \u00b7 \u5343\u624b\u5b9e\u9a8c\u5ba4"
                        textStyle.fontSize: FontSize.XSmall
                        textStyle.fontWeight: FontWeight.Bold
                        textStyle.color: Color.create("#9E4B2E")
                        bottomMargin: 0
                    }
                    Label {
                        text: "\u4e2a\u4eba\u975e\u5546\u4e1a\u514d\u8d39 \u00b7 \u5f00\u6e90\u9879\u76ee"
                        textStyle.fontSize: FontSize.XXSmall
                        textStyle.color: Color.create("#555B55")
                        topMargin: 2
                    }
                }
            }

            // Editorial Title & Story (mirrors BB10 VoLTE OctoLab voice)
            Label {
                topMargin: 22
                text: "\u8ba9\u8001\u9ed1\u8393\n\u518d\u591a\u7528\u4e00\u9635\u3002"
                multiline: true
                textStyle.fontSize: FontSize.XXLarge
                textStyle.fontWeight: FontWeight.W500
                textStyle.color: Color.create("#1C201D")
                textFormat: TextFormat.Plain
            }

            Label {
                topMargin: 8
                text: "\u4e3a\u4ecd\u7136\u559c\u6b22\u5b9e\u4f53\u952e\u76d8\u7684\u4f60\uff0c\u628a\u65e5\u5e38\u5b9e\u7528\u5de5\u5177\u6536\u8fdb\u4e00\u4e2a\u8f7b\u91cf\u5e94\u7528\u3002\n\u7531 OctoLab\uff08\u5343\u624b\u5b9e\u9a8c\u5ba4\uff09\u72ec\u7acb\u5236\u4f5c\u4e0e\u7ef4\u62a4\u3002"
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
                            text: "\u5f00\u6e90\u4e0e\u6388\u6743\u8bf4\u660e"
                            textStyle.color: Color.create("#1C201D")
                            textStyle.fontSize: FontSize.XSmall
                            textStyle.fontWeight: FontWeight.Bold
                            bottomMargin: 4
                        }
                        Label {
                            text: "\u2022 \u91c7\u7528 PolyForm Noncommercial 1.0.0 \u5f00\u6e90\u534f\u8bae\n\u2022 \u4e2a\u4eba\u81ea\u7528\u3001\u5b66\u4e60\u7814\u7a76\u53ca\u975e\u5546\u4e1a\u7528\u9014\u6c38\u4e45\u514d\u8d39\n\u2022 \u5546\u4e1a\u7528\u9014\uff08\u4ee3\u5237/\u9884\u88c5\u552e\u673a/\u4ed8\u8d39\u5206\u53d1\u7b49\uff09\u987b\u8054\u7cfb octoooo@octoooo.com \u4ed8\u8d39\u6388\u6743"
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
                    text: "\u5de5\u5177\u7bb1\u5b98\u7f51"
                    layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                    enabled: !support.opening
                    onClicked: support.openLink("website")
                }
                Button {
                    text: "GitHub \u6e90\u7801"
                    layoutProperties: StackLayoutProperties { spaceQuota: 1 }
                    enabled: !support.opening
                    onClicked: support.openLink("github")
                }
            }

            Button {
                topMargin: 8
                text: "OctoLab \u5343\u624b\u5b9e\u9a8c\u5ba4\u4e3b\u9875"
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
                    text: "\u590d\u5236\u94fe\u63a5"
                    topMargin: 6
                    enabled: !support.opening
                    onClicked: support.copyLink()
                }
            }

            Divider { topMargin: 24; bottomMargin: 18 }

            // Voluntary Token Sponsor / Payment QR Section
            Button {
                text: aboutPage.coffeeExpanded ? "\u6536\u8d77\u8d5e\u8d4f\u7801" : "\u7ed9\u4f5c\u8005\u4e70\u4e9bToken"
                horizontalAlignment: HorizontalAlignment.Fill
                onClicked: aboutPage.coffeeExpanded = !aboutPage.coffeeExpanded
            }

            Label {
                topMargin: 8
                text: "\u559c\u6b22\u7684\u8bdd\uff0c\u968f\u610f\u5c31\u597d\u3002\u4e2a\u4eba\u975e\u5546\u4e1a\u6c38\u4e45\u514d\u8d39\uff0c\u6253\u8d4f\u5b8c\u5168\u81ea\u613f\uff08\u6253\u8d4f\u4e0d\u6784\u6210\u5546\u4e1a\u4f7f\u7528\u6388\u6743\uff09\u3002"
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
                            Option { text: "\u652f\u4ed8\u5b9d"; value: "alipay"; selected: true },
                            Option { text: "\u5fae\u4fe1"; value: "wechat" }
                        ]
                        onSelectedOptionChanged: {
                            if (selectedOption) aboutPage.provider = selectedOption.value
                        }
                    }

                    DropDown {
                        title: "\u4e00\u70b9\u5fc3\u610f"
                        topMargin: 10
                        options: [
                            Option { text: "\u81ea\u9009\u91d1\u989d"; value: "custom"; selected: true },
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
                        accessibility.name: "\u4f5c\u8005\u6536\u6b3e\u4e8c\u7ef4\u7801"
                    }

                    Label {
                        text: aboutPage.amount === "custom"
                              ? "\u7528\u53e6\u4e00\u53f0\u624b\u673a\u626b\u7801\uff0c\u81ea\u884c\u586b\u5199\u91d1\u989d\u3002\u8bf7\u5728\u652f\u4ed8\u5e94\u7528\u4e2d\u6838\u5bf9\u6536\u6b3e\u4eba\u548c\u91d1\u989d\u3002"
                              : "\u7528\u53e6\u4e00\u53f0\u624b\u673a\u626b\u7801\u3002\u8bf7\u5728\u652f\u4ed8\u5e94\u7528\u4e2d\u6838\u5bf9\u6536\u6b3e\u4eba\u548c\u6240\u9009\u91d1\u989d\u3002"
                        multiline: true
                        textStyle.fontSize: FontSize.XSmall
                        textStyle.color: Color.create("#555B55")
                        textFormat: TextFormat.Plain
                    }
                }
            }

            Label {
                topMargin: 24
                text: "OctoBBTools \u00b7 v" + tools.appVersion + " \u00b7 octoooo.com"
                textStyle.fontSize: FontSize.XXSmall
                textStyle.color: Color.create("#757C74")
                textFormat: TextFormat.Plain
            }
        }
    }
}
