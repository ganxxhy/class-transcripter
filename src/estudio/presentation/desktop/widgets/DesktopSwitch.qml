import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared

Switch {
    id: desktopSwitch
    required property var themeWindow
    required property var pageBackend
    property string preference: ""
    Layout.fillWidth: true
    spacing: 10; padding: 2; implicitHeight: Math.max(34, contentItem.implicitHeight+4)
    opacity: enabled ? 1 : .55
    onToggled: { if (preference) desktopSwitch.pageBackend.setDesktopPreference(preference, checked) }
    indicator: Rectangle {
        x: desktopSwitch.leftPadding; y: (desktopSwitch.height-height)/2
        width: 42; height: 24; radius: 12
        color: desktopSwitch.checked ? desktopSwitch.themeWindow.accent : desktopSwitch.themeWindow.theme.switchOff
        border.width: desktopSwitch.visualFocus ? 2 : 0; border.color: desktopSwitch.themeWindow.blue
        Rectangle { width: 18; height: 18; radius: 9; y: 3; x: 3 + 18*desktopSwitch.visualPosition; color: desktopSwitch.checked ? desktopSwitch.themeWindow.accentForeground : "white"; Behavior on x { NumberAnimation { duration: 120 } } }
    }
    contentItem: Label { text: desktopSwitch.text; color: desktopSwitch.enabled ? desktopSwitch.themeWindow.ink : desktopSwitch.themeWindow.mute; font: desktopSwitch.font; leftPadding: desktopSwitch.indicator.width+desktopSwitch.spacing; verticalAlignment: Text.AlignVCenter; wrapMode: Text.Wrap; textFormat: Text.PlainText }
    background: Rectangle { radius: 9; color: desktopSwitch.enabled && desktopSwitch.hovered ? desktopSwitch.themeWindow.hoverColor : "transparent" }
}
