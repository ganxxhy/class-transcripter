import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

MenuItem {
    id: mi
    required property var themeWindow
    padding: 10; implicitHeight: 38
    contentItem: Label { text: mi.text; color: mi.enabled ? mi.themeWindow.ink : mi.themeWindow.mute; font: mi.font; verticalAlignment: Text.AlignVCenter }
    opacity: enabled ? 1 : .5
    background: Rectangle { radius: 8; color: mi.enabled && (mi.highlighted || mi.hovered) ? mi.themeWindow.hoverColor : "transparent" }
}
