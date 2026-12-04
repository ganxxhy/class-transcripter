import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Label {
    id: controlRoot
    required property var themeWindow
    color: controlRoot.themeWindow.mute
    font.pixelSize: 12
    wrapMode: Text.Wrap
    textFormat: Text.PlainText
}
