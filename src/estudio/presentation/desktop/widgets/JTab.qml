import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

TabButton {
    id: tab
    required property var themeWindow
    implicitHeight: 40; padding: 8
    contentItem: Label { text: tab.text; color: tab.checked ? tab.themeWindow.theme.selectedInk : tab.themeWindow.mute; font.weight: tab.checked ? Font.DemiBold : Font.Normal; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
    background: Rectangle { radius: 10; color: tab.checked ? tab.themeWindow.selectedColor : tab.hovered ? tab.themeWindow.hoverColor : "transparent"; border.color: tab.visualFocus ? tab.themeWindow.controlInk : "transparent"; border.width: tab.visualFocus ? 2 : 0 }
}
