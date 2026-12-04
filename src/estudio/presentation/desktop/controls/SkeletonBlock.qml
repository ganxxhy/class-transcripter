import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Rectangle {
    required property var themeWindow
    id: skeleton
    property int lines: 4
    Layout.fillWidth: true
    implicitHeight: 20 + lines*30
    radius: 14
    color: skeleton.themeWindow.paper
    // Keep the panel background stable; only the placeholder lines pulse.
    property real pulse: 0
    SequentialAnimation on pulse {
        loops: Animation.Infinite
        running: skeleton.visible && skeleton.themeWindow.visible && skeleton.themeWindow.visibility !== Window.Minimized
        NumberAnimation { from: 0; to: 1; duration: 1050; easing.type: Easing.InOutSine }
        NumberAnimation { from: 1; to: 0; duration: 1050; easing.type: Easing.InOutSine }
    }
    Column {
        id: skeletonColumnBody
        anchors.fill: parent; anchors.margins: 16; spacing: 12
        Repeater {
            model: skeleton.lines
            Rectangle {
                required property int index
                width: index === skeleton.lines - 1 ? skeletonColumnBody.width*0.58 : skeletonColumnBody.width
                height: index === 0 ? 16 : 12
                radius: 6
                color: skeleton.themeWindow.blend(skeleton.themeWindow.paper, skeleton.themeWindow.line, 0.32 + skeleton.pulse * 0.15)
            }
        }
    }
}
