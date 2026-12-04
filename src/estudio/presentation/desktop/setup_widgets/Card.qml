import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared

Rectangle {
    id: card
    required property var themeWindow
    default property alias content: body.data
    property int inset: 20
    color: Qt.rgba(card.themeWindow.surface.r,card.themeWindow.surface.g,card.themeWindow.surface.b,card.themeWindow.effectiveCardOpacity); radius: 18
    border.width: 0
    implicitHeight: body.implicitHeight + 2*inset
    implicitWidth: body.implicitWidth + 2*inset
    property Item shadowItem: SoftShadow { themeWindow: card.themeWindow; parent: card }
    ColumnLayout { id: body; anchors.fill: parent; anchors.margins: card.inset; spacing: 13 }
}
