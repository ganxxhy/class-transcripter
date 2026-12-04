import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Image {
    id: controlRoot
    required property var themeWindow
    property string symbol: "home"
    property color tint: controlRoot.themeWindow.blue
    source: symbol ? "image://jornada-icons/"+symbol+"/"+String(tint).slice(1) : ""
    readonly property int rasterSize: symbol === "github" ? 32 : 22
    sourceSize: Qt.size(rasterSize, rasterSize)
    fillMode: Image.PreserveAspectFit
    width: 19
    height: 19
    Accessible.ignored: true
}
