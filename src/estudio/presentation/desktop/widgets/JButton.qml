import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

Button {
    id: action
    required property var themeWindow
    required property string buttonFont
    property bool primary: false
    property bool danger: false
    property bool subtle: false
    property bool quickAction: false
    property string symbol: ""
    readonly property int symbolSize: symbol === "github" ? 22 : 16
    readonly property color buttonFill: !enabled ? action.themeWindow.disabledColor : primary ? (down ? action.themeWindow.accentPressed : hovered ? action.themeWindow.accentHover : action.themeWindow.accent) : quickAction ? (down ? action.themeWindow.theme.quickActionPressed : hovered ? action.themeWindow.theme.quickActionHover : action.themeWindow.theme.quickAction) : down ? action.themeWindow.secondaryPressed : hovered ? action.themeWindow.secondaryHover : subtle ? "transparent" : action.themeWindow.secondaryColor
    readonly property color buttonInk: !enabled ? action.themeWindow.mute : primary ? action.themeWindow.accentForeground : danger ? action.themeWindow.dangerColor : action.themeWindow.ink
    font.family: action.buttonFont
    font.pixelSize: 13
    font.weight: Font.DemiBold
    implicitHeight: 38
    leftPadding: 13
    rightPadding: 13
    padding: 8
    contentItem: RowLayout {
        spacing: 7
        Shared.JIcon { themeWindow: action.themeWindow; symbol: action.symbol; visible: action.symbol !== ""; tint: action.primary ? action.buttonInk : !action.enabled ? action.themeWindow.mute : action.danger ? action.themeWindow.dangerColor : action.themeWindow.controlInk; Layout.preferredWidth: action.symbolSize; Layout.preferredHeight: action.symbolSize; Layout.alignment: Qt.AlignVCenter }
        Label { objectName: "buttonLabel"; text: action.text; color: action.buttonInk; font: action.font; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; Layout.fillWidth: true; textFormat: Text.PlainText }
    }
    background: Rectangle {
        radius: 11
        color: action.buttonFill
        border.color: action.visualFocus ? action.themeWindow.controlInk : "transparent"
        border.width: action.visualFocus ? 2 : 0
    }
    opacity: enabled ? 1 : .65
}
