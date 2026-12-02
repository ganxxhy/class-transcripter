import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

ColumnLayout {
    id: heading
    required property var themeWindow
    required property string headingFont
    property string label: ""
    property string description: ""
    property bool backVisible: false
    property bool backEnabled: true
    property string backLabel: "Volver"
    signal backRequested()
    spacing: 5
    Layout.fillWidth: true
    RowLayout {
        Layout.fillWidth: true; spacing: 8
        Button {
            id: headingBack
            objectName: "contextBackButton"
            visible: heading.backVisible
            enabled: heading.backEnabled
            Layout.preferredWidth: 32; Layout.preferredHeight: 34
            Layout.alignment: Qt.AlignVCenter
            padding: 5; hoverEnabled: true
            Accessible.name: heading.backLabel
            ToolTip.visible: hovered; ToolTip.text: heading.backLabel; ToolTip.delay: 450
            contentItem: Item {
                Shared.JIcon { themeWindow: heading.themeWindow; symbol: "arrow"; rotation: 180; tint: headingBack.hovered || headingBack.down ? heading.themeWindow.skyText : heading.themeWindow.skyMuted; anchors.centerIn: parent; width: 23; height: 23 }
            }
            background: Rectangle { color: "transparent"; radius: 7; border.width: headingBack.visualFocus ? 1 : 0; border.color: heading.themeWindow.skyText }
            onClicked: heading.backRequested()
        }
        Shared.Head { themeWindow: heading.themeWindow; headingFont: heading.headingFont; text: heading.label; color: heading.themeWindow.skyText; font.pixelSize: 33; Layout.fillWidth: true }
    }
    Shared.Body { themeWindow: heading.themeWindow; text: heading.description; color: heading.themeWindow.skyMuted; Layout.fillWidth: true; visible: text !== "" }
}
