import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

Rectangle {
    id: widgetRoot
    required property var themeWindow
    property string label: ""
    property color tint: "#54657B"
    implicitHeight: 25
    implicitWidth: pillText.implicitWidth+18
    radius: 12
    color: widgetRoot.themeWindow.blend(widgetRoot.themeWindow.surface,tint,widgetRoot.themeWindow.darkTheme ? .22 : .12)
    Label { id: pillText; anchors.centerIn: parent; text: parent.label; font.pixelSize: 11; font.weight: Font.DemiBold; color: widgetRoot.themeWindow.darkTheme ? widgetRoot.themeWindow.blend(Qt.color(parent.tint),Qt.color("#FFFFFF"),.48) : Qt.darker(parent.tint,1.35); textFormat: Text.PlainText }
}
