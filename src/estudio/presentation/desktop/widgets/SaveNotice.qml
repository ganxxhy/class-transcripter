import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared

Rectangle {
    id: notice
    required property var themeWindow
    property bool pending: false
    property string confirmation: ""
    visible: pending || confirmation !== ""
    Layout.fillWidth: true
    readonly property color noticeColor: pending ? (notice.themeWindow.darkTheme ? "#F8BF72" : "#854A08") : (notice.themeWindow.darkTheme ? "#9CE3B7" : "#17633A")
    readonly property string noticeIcon: pending ? "circle-alert" : "check"
    implicitHeight: Math.max(noticeText.implicitHeight, 18) + 18
    radius: 9; border.width: 0
    color: notice.themeWindow.blend(notice.themeWindow.surface, noticeColor, notice.themeWindow.darkTheme ? .12 : .08)
    RowLayout {
        anchors.fill: parent; anchors.margins: 9; spacing: 8
        Shared.JIcon { themeWindow: notice.themeWindow; symbol: notice.noticeIcon; tint: notice.noticeColor; Layout.preferredWidth: 18; Layout.preferredHeight: 18; Layout.alignment: Qt.AlignVCenter }
        Shared.Small { themeWindow: notice.themeWindow; id: noticeText; text: notice.pending ? "Tienes cambios sin guardar. Pulsa Guardar para aplicarlos." : notice.confirmation; color: notice.noticeColor; Layout.fillWidth: true; Layout.alignment: Qt.AlignVCenter }
    }
    function saved(message) { confirmation=message; confirmationTimer.restart() }
    Timer { id: confirmationTimer; interval: 4500; onTriggered: notice.confirmation="" }
}
