import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared

Item {
    id: avatar
    required property var themeWindow
    property int size: 38
    implicitWidth: size; implicitHeight: size
    Rectangle {
        id: circle
        objectName: "avatarCircle"
        anchors.centerIn: parent
        width: Math.min(avatar.size, avatar.width, avatar.height)
        height: width; radius: width/2
        color: avatar.themeWindow.accent
        Label { anchors.centerIn: parent; text: (avatar.themeWindow.cfg.name || avatar.themeWindow.dash.name || "E").charAt(0).toUpperCase(); textFormat: Text.PlainText; color: avatar.themeWindow.accentForeground; font.weight: Font.Bold; font.pixelSize: circle.width*.42; visible: !avatarPhoto.visible }
        Image { id: avatarPhoto; anchors.fill: parent; source: avatar.themeWindow.cfg.avatarUrl || ""; sourceSize.width: 256; sourceSize.height: 256; visible: status===Image.Ready; fillMode: Image.PreserveAspectFit; asynchronous: true }
    }
}
