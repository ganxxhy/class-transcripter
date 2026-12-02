import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

CheckBox {
    required property var themeWindow
    id: check
    spacing: 9; padding: 4; implicitHeight: 30
    indicator: Rectangle {
        x: check.leftPadding; y: (check.height-height)/2; width: 21; height: 21; radius: 7
        color: !check.enabled ? check.themeWindow.disabledColor : check.checked ? check.themeWindow.accent : check.themeWindow.surface
        border.color: check.activeFocus ? check.themeWindow.blue : check.checked ? check.themeWindow.accent : check.themeWindow.inputBorder
        border.width: check.activeFocus ? 2 : 1
        opacity: check.enabled ? 1 : 0.75
        Text { anchors.centerIn: parent; text: check.checked ? "✓" : ""; color: check.enabled ? check.themeWindow.accentForeground : check.themeWindow.mute; font.pixelSize: 16; font.bold: true }
    }
    contentItem: Label { text: check.text; color: check.enabled ? check.themeWindow.ink : check.themeWindow.mute; font: check.font; leftPadding: check.indicator.width+check.spacing; verticalAlignment: Text.AlignVCenter; opacity: check.enabled ? 1 : 0.8 }
    opacity: enabled ? 1 : .55
    background: Rectangle { radius: 9; color: check.enabled && check.hovered ? check.themeWindow.hoverColor : "transparent" }
}
