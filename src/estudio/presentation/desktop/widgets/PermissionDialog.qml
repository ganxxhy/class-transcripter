import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared

JDialog {
    id: permission
    width: Math.min(640,permission.themeWindow.width-40)
    padding: 18
    header: Item {
        implicitHeight: warningHeader.implicitHeight+24
        RowLayout {
            id: warningHeader
            anchors.fill: parent
            anchors.leftMargin: 20; anchors.rightMargin: 20; anchors.topMargin: 17; anchors.bottomMargin: 7
            spacing: 10
            Shared.JIcon { themeWindow: permission.themeWindow; symbol: "shield-alert"; tint: permission.themeWindow.darkTheme ? "#FFD08A" : "#B45309"; Layout.preferredWidth: 24; Layout.preferredHeight: 24 }
            Label { text: permission.title; color: permission.themeWindow.ink; font.family: permission.headingFont; font.pixelSize: 21; font.weight: Font.DemiBold; wrapMode: Text.Wrap; Layout.fillWidth: true }
        }
    }
    footer: DialogButtonBox {
        spacing: 9; padding: 14; alignment: Qt.AlignRight
        buttonLayout: DialogButtonBox.MacLayout
        delegate: JButton { themeWindow: permission.themeWindow; buttonFont: permission.buttonFont; primary: DialogButtonBox.buttonRole === DialogButtonBox.AcceptRole }
        background: Rectangle { color: "transparent" }
    }
}
