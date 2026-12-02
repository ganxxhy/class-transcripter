import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

TextField {
    required property var themeWindow
    id: field
    color: field.themeWindow.ink; placeholderTextColor: field.themeWindow.mute
    selectionColor: field.themeWindow.accent; selectedTextColor: field.themeWindow.accentForeground
    leftPadding: 12; rightPadding: 12; topPadding: 8; bottomPadding: 8
    opacity: enabled ? 1 : .55
    background: Rectangle { implicitHeight: 40; radius: 11; color: field.enabled ? field.themeWindow.surface : field.themeWindow.disabledColor; border.color: field.activeFocus ? field.themeWindow.blue : field.themeWindow.inputBorder; border.width: field.activeFocus ? 2 : 1 }
}
