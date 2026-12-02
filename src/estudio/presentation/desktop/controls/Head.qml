import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Label {
    id: controlRoot
    required property var themeWindow
    required property string headingFont
    color: controlRoot.themeWindow.ink
    font.family: controlRoot.headingFont
    font.pixelSize: 23
    font.weight: Font.DemiBold
    wrapMode: Text.Wrap
    textFormat: Text.PlainText
}
