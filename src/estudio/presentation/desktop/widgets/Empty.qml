import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

Rectangle {
    id: widgetRoot
    required property var themeWindow
    property string label: "No hay datos todavía."
    Layout.fillWidth: true
    implicitHeight: Math.max(64, emptyText.implicitHeight+24)
    radius: 12
    color: widgetRoot.themeWindow.paper
    Shared.Body { themeWindow: widgetRoot.themeWindow; id: emptyText; anchors.fill: parent; anchors.margins: 12; text: parent.label; color: widgetRoot.themeWindow.mute; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
}
