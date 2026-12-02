import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

Menu {
    id: widgetRoot
    required property var themeWindow
    popupType: Popup.Item
    padding: 5; width: 220
    background: Rectangle { radius: 13; color: widgetRoot.themeWindow.surface; border.color: widgetRoot.themeWindow.inputBorder }
}
