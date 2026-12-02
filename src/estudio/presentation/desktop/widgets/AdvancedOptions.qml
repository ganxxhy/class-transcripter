import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import ".." as Desktop

Rectangle {
    id: advanced
    required property var themeWindow
    default property alias content: advancedBody.data
    property string description: ""
    property bool expanded: false
    Layout.fillWidth: true
    radius: 12; color: advanced.themeWindow.disclosureColor; border.width: 0
    implicitHeight: advancedLayout.implicitHeight + 20
    ColumnLayout {
        id: advancedLayout
        anchors.fill: parent; anchors.margins: 10; spacing: 10
        Button {
            id: advancedHeader
            Layout.fillWidth: true; implicitHeight: advancedHeaderContent.implicitHeight+12
            onClicked: advanced.expanded = !advanced.expanded
            background: Rectangle { radius: 8; color: advancedHeader.down ? advanced.themeWindow.pressedColor : advancedHeader.hovered ? advanced.themeWindow.hoverColor : "transparent"; border.width: advancedHeader.visualFocus ? 2 : 0; border.color: advanced.themeWindow.controlInk }
            contentItem: RowLayout {
                id: advancedHeaderContent
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 3
                    Shared.Body { themeWindow: advanced.themeWindow; text: "Opciones avanzadas"; font.weight: Font.DemiBold; Layout.fillWidth: true }
                    Shared.Small { themeWindow: advanced.themeWindow; text: advanced.description; Layout.fillWidth: true }
                }
                Desktop.Chevron { strokeColor: advanced.themeWindow.mute; expanded: advanced.expanded; Layout.alignment: Qt.AlignVCenter }
            }
        }
        Separator { themeWindow: advanced.themeWindow; visible: advanced.expanded }
        ColumnLayout { id: advancedBody; Layout.fillWidth: true; spacing: 10; visible: advanced.expanded }
    }
}
