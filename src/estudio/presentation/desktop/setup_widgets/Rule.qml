import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared

Rectangle {
    id: widgetRoot
    required property var themeWindow
    Layout.fillWidth: true; implicitHeight: 1; color: widgetRoot.themeWindow.line
}
