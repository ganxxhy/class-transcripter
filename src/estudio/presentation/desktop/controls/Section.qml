import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RowLayout {
    id: controlRoot
    required property var themeWindow
    property string symbol: "book"
    property string label: ""
    property string caption: ""
    spacing: 8
    JIcon { themeWindow: controlRoot.themeWindow; symbol: parent.symbol; Layout.preferredWidth: 19; Layout.preferredHeight: 19 }
    Body { themeWindow: controlRoot.themeWindow; text: parent.label; font.weight: Font.Bold; Layout.fillWidth: true }
    Small { themeWindow: controlRoot.themeWindow; text: parent.caption; visible: text !== "" }
}
