import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Label {
    id: controlRoot
    required property var themeWindow
    color: controlRoot.themeWindow.ink
    font.pixelSize: 14
    wrapMode: Text.Wrap
    textFormat: Text.PlainText
}
