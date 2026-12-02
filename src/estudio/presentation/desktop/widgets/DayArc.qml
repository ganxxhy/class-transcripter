import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

Canvas {
    id: arc
    required property var themeWindow
    required property string clockFont
    property var slots: []
    property int currentMinute: 0
    Layout.fillWidth: true
    // Preserve the shallow half-ellipse regardless of extra card height.
    implicitHeight: radiusY + 59
    Layout.minimumHeight: implicitHeight
    Layout.preferredHeight: implicitHeight
    Layout.maximumHeight: implicitHeight
    readonly property int firstMinute: {
        var earliest = 480
        for (var i = 0; i < slots.length; i++)
            earliest = Math.min(earliest, Math.floor(slots[i].startMin / 60) * 60)
        return earliest
    }
    readonly property int lastMinute: 1440
    readonly property real centerX: width / 2
    readonly property real centerY: height - 35
    readonly property real radiusX: Math.max(0, Math.min(width / 2 - 25, 340))
    readonly property real radiusY: radiusX * 8 / 9
    readonly property var tickMinutes: {
        var values = []
        for (var t = firstMinute; t <= lastMinute; t += 240) values.push(t)
        if (values[values.length - 1] !== lastMinute) values.push(lastMinute)
        return values
    }
    function arcPoint(t) {
        var angle = Math.PI * (1 - (t - firstMinute) / (lastMinute - firstMinute))
        return {x: centerX + radiusX * Math.cos(angle), y: centerY - radiusY * Math.sin(angle)}
    }
    Repeater {
        model: arc.tickMinutes
        Label {
            required property int modelData
            text: ("0" + Math.floor(modelData / 60)).slice(-2) + ":00"
            font.family: arc.clockFont
            font.pixelSize: 11
            color: arc.themeWindow.mute
            x: arc.arcPoint(modelData).x - width / 2
            y: arc.centerY + 10
            visible: arc.radiusX > 0 && arc.radiusY > 0
        }
    }
    Connections { target: arc.themeWindow; function onThemeChanged() { arc.requestPaint() } }
    onSlotsChanged: requestPaint()
    onCurrentMinuteChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onPaint: {
        var c=getContext("2d"); c.clearRect(0,0,width,height)
        var min=firstMinute, max=lastMinute
        if (radiusX<=0 || radiusY<=0) return
        function point(t) { return arc.arcPoint(t) }
        function path(a,b,stroke,w) {
            var p=point(a); c.beginPath(); c.moveTo(p.x,p.y)
            for(var j=1;j<=48;j++){p=point(a+(b-a)*j/48);c.lineTo(p.x,p.y)}
            c.lineWidth=w; c.lineCap="round"; c.strokeStyle=stroke; c.stroke()
        }
        path(min,max,arc.themeWindow.line,8)
        for(var k=0;k<slots.length;k++) {
            var s=slots[k]; path(s.startMin+2,s.endMin-2,s.color,8)
        }
        if (currentMinute>=min && currentMinute<=max) {
            var now=point(currentMinute); var halo=c.createRadialGradient(now.x,now.y,6,now.x,now.y,24); halo.addColorStop(0,"rgba(255,160,91,0.42)"); halo.addColorStop(1,"rgba(255,122,47,0)")
            c.beginPath(); c.arc(now.x,now.y,24,0,Math.PI*2); c.fillStyle=halo; c.fill()
            var glow=c.createRadialGradient(now.x-3,now.y-4,0,now.x,now.y,11); glow.addColorStop(0,"#FFD2A8"); glow.addColorStop(.58,"#FF7A2F"); glow.addColorStop(1,"#F25F1A")
            c.beginPath(); c.arc(now.x,now.y,10,0,Math.PI*2); c.fillStyle=glow; c.fill()
        }
    }
}
