import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared

Rectangle {
    id: tile
    required property var themeWindow
    property string label: ""
    property alias value: stepper.value
    Layout.fillWidth: true; Layout.preferredWidth: 1
    implicitWidth: 164; implicitHeight: marginContent.implicitHeight + 20
    radius: 12; color: tile.themeWindow.paper; border.width: 0
    ColumnLayout {
        id: marginContent
        anchors.fill: parent; anchors.margins: 10; spacing: 8
        Shared.Body { themeWindow: tile.themeWindow; text: tile.label; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; font.weight: Font.Medium }
        Shared.JSpin { themeWindow: tile.themeWindow; id: stepper; objectName: tile.objectName + "Spin"
            from: 0; to: 120; editable: true
            Accessible.name: tile.label + " (minutos)"
            Layout.fillWidth: true; Layout.maximumWidth: 168; Layout.alignment: Qt.AlignHCenter
        }
    }
}
