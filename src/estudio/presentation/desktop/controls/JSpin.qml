import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

SpinBox {
    required property var themeWindow
    id: spin
    implicitWidth: 168; implicitHeight: 40
    leftPadding: 40; rightPadding: 40; topPadding: 2; bottomPadding: 2
    opacity: enabled ? 1 : .55
    background: Item {
        // Only the editable number is outlined, like other text fields.
        Rectangle {
            x: spin.leftPadding; y: 2
            width: Math.max(0, parent.width-spin.leftPadding-spin.rightPadding)
            height: parent.height-4; radius: 9
            color: spin.enabled ? spin.themeWindow.surface : spin.themeWindow.disabledColor
            border.color: spin.activeFocus ? spin.themeWindow.blue : spin.themeWindow.inputBorder
            border.width: spin.activeFocus ? 2 : 1
        }
    }
    contentItem: TextInput {
        text: spin.textFromValue(spin.value,spin.locale); color: spin.themeWindow.ink
        selectionColor: spin.themeWindow.accent; selectedTextColor: spin.themeWindow.accentForeground
        horizontalAlignment: Qt.AlignHCenter; verticalAlignment: Qt.AlignVCenter
        readOnly: !spin.editable; validator: spin.validator
        inputMethodHints: Qt.ImhFormattedNumbersOnly
        font: spin.font; clip: true
    }
    up.indicator: Rectangle {
        x: spin.width-width; y: 2; width: 34; height: spin.height-4; radius: 9
        color: spin.up.pressed ? spin.themeWindow.pressedColor : spin.up.hovered ? spin.themeWindow.hoverColor : spin.themeWindow.controlColor
        opacity: spin.enabled && spin.value < spin.to ? 1 : .45
        Text { anchors.centerIn: parent; text: "+"; color: spin.themeWindow.controlInk; font.pixelSize: 20; font.weight: Font.DemiBold }
    }
    down.indicator: Rectangle {
        x: 0; y: 2; width: 34; height: spin.height-4; radius: 9
        color: spin.down.pressed ? spin.themeWindow.pressedColor : spin.down.hovered ? spin.themeWindow.hoverColor : spin.themeWindow.controlColor
        opacity: spin.enabled && spin.value > spin.from ? 1 : .45
        Text { anchors.centerIn: parent; text: "−"; color: spin.themeWindow.controlInk; font.pixelSize: 20; font.weight: Font.DemiBold }
    }
}
