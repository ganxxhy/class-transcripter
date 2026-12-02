import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

ColumnLayout {
    id: summaryControl
    required property var themeWindow
    required property var pageBackend
    Layout.fillWidth: true
    spacing: 5
    Switch {
        id: automaticSwitch
        objectName: "autoSummarySwitch"
        Layout.fillWidth: true
        text: "Generar resúmenes automáticamente"
        checked: !!summaryControl.themeWindow.dash.autoSummaries
        enabled: !summaryControl.pageBackend.busy
        onToggled: summaryControl.pageBackend.setAutoSummaries(checked)
        spacing: 10
        padding: 2
        font.weight: Font.DemiBold
        implicitHeight: Math.max(34, contentItem.implicitHeight + topPadding + bottomPadding)
        opacity: enabled ? 1 : .55
        indicator: Rectangle {
            id: switchTrack
            objectName: "autoSummaryTrack"
            x: automaticSwitch.leftPadding
            y: (automaticSwitch.height-height)/2
            width: 42; height: 24; radius: height/2
            color: automaticSwitch.checked ? summaryControl.themeWindow.accent : summaryControl.themeWindow.theme.switchOff
            border.width: automaticSwitch.visualFocus ? 2 : 0
            border.color: summaryControl.themeWindow.blue
            Rectangle {
                width: 18; height: 18; radius: width/2
                y: (parent.height-height)/2
                x: 3 + (parent.width-width-6)*automaticSwitch.visualPosition
                color: automaticSwitch.checked ? summaryControl.themeWindow.accentForeground : "#FFFFFF"
                Behavior on x { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
            }
        }
        contentItem: Label {
            text: automaticSwitch.text
            color: automaticSwitch.enabled ? summaryControl.themeWindow.ink : summaryControl.themeWindow.mute
            font: automaticSwitch.font
            leftPadding: automaticSwitch.indicator.width+automaticSwitch.spacing
            verticalAlignment: Text.AlignVCenter
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }
        background: Rectangle { radius: 9; color: automaticSwitch.enabled && automaticSwitch.hovered ? summaryControl.themeWindow.hoverColor : "transparent" }
    }
    Shared.Small { themeWindow: summaryControl.themeWindow; Layout.fillWidth: true
        text: !summaryControl.themeWindow.dash.autoSummaries ? "Desactivado · Solo se generan resúmenes cuando los solicitas." : !summaryControl.themeWindow.cfg.localSummaries ? "Activado · Requiere configurar un proveedor de IA." : "Activado · Se generan al finalizar las nuevas transcripciones y pueden consumir tokens o cuota del proveedor."
    }
}
