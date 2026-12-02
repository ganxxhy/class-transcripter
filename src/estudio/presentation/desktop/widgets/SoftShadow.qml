import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

BorderImage {
    id: widgetRoot
    required property var themeWindow
    anchors.fill: parent
    anchors.leftMargin: -24; anchors.rightMargin: -24
    anchors.topMargin: -20; anchors.bottomMargin: -24
    z: -1
    source: widgetRoot.themeWindow.darkTheme ? "../assets/card-shadow-dark.png" : "../assets/card-shadow-light.png"
    border.left: 48; border.right: 48; border.top: 44; border.bottom: 48
    horizontalTileMode: BorderImage.Stretch; verticalTileMode: BorderImage.Stretch
    opacity: widgetRoot.themeWindow.darkTheme ? .68 : .58
}
