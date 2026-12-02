import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

TextArea {
    required property var themeWindow
    id: area
    color: area.themeWindow.ink; placeholderTextColor: area.themeWindow.mute
    selectionColor: area.themeWindow.accent; selectedTextColor: area.themeWindow.accentForeground
    padding: 12
    opacity: enabled ? 1 : .55
    background: Rectangle { radius: 11; color: area.themeWindow.paper; border.color: area.activeFocus ? area.themeWindow.blue : area.themeWindow.inputBorder; border.width: area.activeFocus ? 2 : 1 }
}
