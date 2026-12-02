import QtQuick

// One resolution-independent indicator for all dropdowns and disclosures.
Canvas {
    id: chevron
    property color strokeColor: "#54657b"
    property bool expanded: false
    implicitWidth: 12
    implicitHeight: 8
    width: implicitWidth
    height: implicitHeight
    rotation: expanded ? 180 : 0
    onStrokeColorChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onPaint: {
        var c = getContext("2d")
        c.clearRect(0, 0, width, height)
        c.beginPath()
        c.moveTo(1, 1)
        c.lineTo(width / 2, height - 2)
        c.lineTo(width - 1, 1)
        c.strokeStyle = chevron.strokeColor
        c.lineWidth = 1.6
        c.lineCap = "round"
        c.lineJoin = "round"
        c.stroke()
    }
}
