import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

Rectangle {
    id: card
    required property var themeWindow
    default property alias content: body.data
    property int inset: 20
    property bool pendingChanges: false
    property color cardFill: pendingChanges ? card.themeWindow.blend(card.themeWindow.surface, card.themeWindow.warningColor, card.themeWindow.darkTheme ? .075 : .045) : card.themeWindow.surface
    color: Qt.rgba(cardFill.r,cardFill.g,cardFill.b,card.themeWindow.effectiveCardOpacity); radius: 18
    border.width: 0
    implicitHeight: body.implicitHeight + 2*inset
    implicitWidth: body.implicitWidth + 2*inset
    property Item shadowItem: SoftShadow { themeWindow: card.themeWindow; parent: card }
    ColumnLayout { id: body; anchors.fill: parent; anchors.margins: card.inset; spacing: 13 }
}
