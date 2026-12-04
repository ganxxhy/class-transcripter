import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared

Rectangle {
    id: info
    required property var themeWindow
    property string message: ""
    property string symbol: "doc"
    property bool warning: false
    Layout.fillWidth: true; radius: 14
    color: info.themeWindow.blend(info.themeWindow.paper,warning ? Qt.color("#F08C00") : info.themeWindow.accent,.09)
    implicitHeight: infoRow.implicitHeight+26
    RowLayout {
        id: infoRow; anchors.fill: parent; anchors.margins: 13; spacing: 10
        Shared.JIcon { themeWindow: info.themeWindow; symbol: info.symbol; tint: info.warning ? info.themeWindow.dangerColor : info.themeWindow.blue; Layout.preferredWidth: 22; Layout.preferredHeight: 22; Layout.alignment: Qt.AlignTop }
        Shared.Body { themeWindow: info.themeWindow; text: info.message; Layout.fillWidth: true }
    }
}
