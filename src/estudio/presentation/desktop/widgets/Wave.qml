import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

Rectangle {
    id: wave
    required property var themeWindow
    required property var pageBackend
    property real level: 0
    property bool listening: false
    property var history: Array(45).fill(0)
    Layout.fillWidth: true
    implicitHeight: 126
    color: wave.themeWindow.paper; radius: 18
    onListeningChanged: if (!listening) history=Array(45).fill(0)
    onHistoryChanged: waveform.requestPaint()
    Connections { target: wave.pageBackend; enabled: wave.listening && wave.visible; function onAudioLevelChanged() { wave.history=wave.history.slice(1).concat([wave.pageBackend.audioLevel]) } }
    Connections { target: wave.themeWindow; function onThemeChanged() { waveform.requestPaint() } }
    Canvas {
        id: waveform
        anchors.fill: parent; anchors.margins: 16
        renderTarget: Canvas.Image
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            var c=getContext("2d"); c.clearRect(0,0,width,height)
            if(width<=0 || height<=0) return
            var gap=width/45
            c.lineWidth=Math.min(6,gap*.55); c.lineCap="round"
            c.strokeStyle=wave.listening ? wave.themeWindow.teal : wave.themeWindow.line
            c.beginPath()
            for(var i=0;i<45;i++) {
                var h=Math.max(2,height*(wave.listening ? .02+.93*wave.history[i] : .02))
                var x=(i+.5)*gap
                c.moveTo(x,(height-h)/2); c.lineTo(x,(height+h)/2)
            }
            c.stroke()
        }
    }
}
