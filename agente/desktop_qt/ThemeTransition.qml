import QtQuick

// Crossfade the previous rendered scene over the live new palette. Unlike a
// neutral veil, this preserves the actual shapes and colors at both endpoints.
// Keep the real controls live, switch their palette atomically, and never grab
// the overlay itself (or the main window's separate status footer).
Item {
    id: transition
    required property var incoming
    required property Item scene
    property bool motion: true
    property bool ready: false
    property var displayed: null
    property bool capturing: false
    property int generation: 0
    property var capturedFrame: null
    readonly property bool transitioning: capturing || fade.running
    readonly property real previousOpacity: previousFrame.opacity
    signal paletteReady(var value)
    enabled: false
    Accessible.ignored: true
    z: 50
    clip: true

    function applyIncoming() {
        displayed = incoming
        paletteReady(displayed)
    }
    function clearFrame() {
        generation += 1
        captureTimeout.stop()
        capturing = false
        fade.stop()
        previousFrame.opacity = 0
        previousFrame.source = ""
        capturedFrame = null
    }
    function finishImmediately() {
        clearFrame()
        if (incoming) applyIncoming()
    }
    function startFade() {
        if (!capturing || previousFrame.status !== Image.Ready) return
        if (!motion || !incoming || !displayed || !!displayed.dark === !!incoming.dark) {
            finishImmediately()
            return
        }
        captureTimeout.stop()
        previousFrame.opacity = 1
        applyIncoming()
        capturing = false
        fade.start()
    }
    function refresh() {
        if (!ready || !incoming) return
        if (!motion) {
            finishImmediately()
            return
        }
        // Coalesce updates during a capture/fade; the most recent palette is
        // applied when the frame is ready or when the current fade completes.
        if (transitioning) return
        if (!displayed || !!displayed.dark === !!incoming.dark) {
            applyIncoming()
            return
        }
        if (!scene || !scene.visible || scene.width < 1 || scene.height < 1) {
            finishImmediately()
            return
        }
        capturing = true
        generation += 1
        var token = generation
        captureTimeout.restart()
        var accepted = scene.grabToImage(function(result) {
            if (token !== transition.generation || !transition.capturing) return
            if (!result || !result.url) {
                transition.finishImmediately()
                return
            }
            // Hold the grab result until the image is no longer needed.
            transition.capturedFrame = result
            previousFrame.source = result.url
            transition.startFade()
        })
        if (!accepted) finishImmediately()
    }
    onIncomingChanged: refresh()
    onMotionChanged: refresh()
    onWidthChanged: if (ready && transitioning) finishImmediately()
    onHeightChanged: if (ready && transitioning) finishImmediately()
    Component.onCompleted: {
        applyIncoming()
        ready = true
    }
    Timer {
        id: captureTimeout
        interval: 300
        onTriggered: transition.finishImmediately()
    }
    Image {
        id: previousFrame
        objectName: "themePreviousFrame"
        anchors.fill: parent
        opacity: 0
        visible: opacity > 0
        fillMode: Image.Stretch
        asynchronous: false
        // The grab-result URL is backed by Qt Quick's image cache.
        smooth: true
        onStatusChanged: {
            if (!transition.capturing) return
            if (status === Image.Ready) transition.startFade()
            else if (status === Image.Error) transition.finishImmediately()
        }
    }
    NumberAnimation {
        id: fade
        target: previousFrame
        property: "opacity"
        to: 0
        duration: 650
        easing.type: Easing.InOutSine
        onFinished: {
            transition.clearFrame()
            transition.refresh()
        }
    }
}
