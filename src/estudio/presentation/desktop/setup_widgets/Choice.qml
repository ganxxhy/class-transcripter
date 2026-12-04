import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared

Shared.JCombo {
    id: widgetRoot
    required property var setupBackend
    property string setting: ""
    property var selected: null
    Layout.fillWidth: true
    textRole: "label"; valueRole: "value"
    currentIndex: widgetRoot.themeWindow.indexOf(model,selected,"value")
    onActivated: function(index) {
        if (optionAvailable(index)) widgetRoot.setupBackend.setValue(setting,currentValue)
        else currentIndex=widgetRoot.themeWindow.indexOf(model,selected,"value")
    }
}
