import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".." as Desktop

ComboBox {
    required property var themeWindow
    id: combo
    property var disabledIndexes: []
    function optionAvailable(i) { return disabledIndexes.indexOf(i) === -1 }
    implicitHeight: 40; leftPadding: 12; rightPadding: 34
    contentItem: Label { text: combo.displayText; font: combo.font; color: combo.enabled && combo.optionAvailable(combo.currentIndex) ? combo.themeWindow.ink : combo.themeWindow.mute; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
    indicator: Desktop.Chevron {
        x: combo.width-width-13; y: (combo.height-height)/2
        strokeColor: combo.themeWindow.mute
    }
    opacity: enabled ? 1 : .55
    background: Rectangle {
        radius: 11
        color: !combo.enabled ? combo.themeWindow.disabledColor : combo.down || combo.popup.visible ? combo.themeWindow.pressedColor : combo.hovered ? combo.themeWindow.hoverColor : combo.themeWindow.controlColor
        // No persistent outline; retain the keyboard-only focus indicator.
        border.color: combo.themeWindow.controlInk; border.width: combo.visualFocus ? 2 : 0
    }
    delegate: ItemDelegate {
        id: option
        required property int index
        width: ListView.view ? ListView.view.width : combo.width-8
        enabled: combo.optionAvailable(index)
        opacity: enabled ? 1 : .55
        text: combo.textAt(index); implicitHeight: 36; highlighted: enabled && combo.highlightedIndex===index
        contentItem: Label { text: option.text; color: option.enabled ? combo.themeWindow.ink : combo.themeWindow.mute; font: combo.font; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter }
        background: Rectangle {
            radius: 0
            topLeftRadius: option.index === 0 ? 9 : 0
            topRightRadius: topLeftRadius
            bottomLeftRadius: option.index === combo.count - 1 ? 9 : 0
            bottomRightRadius: bottomLeftRadius
            color: !option.enabled ? "transparent" : option.highlighted || option.hovered ? combo.themeWindow.theme.menuHover : option.index === combo.currentIndex ? combo.themeWindow.theme.menuSelected : "transparent"
        }
    }
    popup: Popup {
        popupType: Popup.Item
        y: combo.height+4; width: combo.width; padding: 4
        height: Math.min(280, list.contentHeight+8, combo.themeWindow.height-50)
        contentItem: ListView { id: list; clip: true; model: combo.popup.visible ? combo.delegateModel : null; currentIndex: combo.highlightedIndex; ScrollIndicator.vertical: ScrollIndicator {} }
        background: Rectangle { radius: 13; color: combo.themeWindow.theme.menu; border.width: 0 }
    }
}
