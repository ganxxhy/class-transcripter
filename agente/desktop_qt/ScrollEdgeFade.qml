import QtQuick
import QtQuick.Effects

// A viewport-sized alpha mask. Keep this item a sibling of the Flickable,
// not inside its scrolling content or the layer that samples the mask.
Item {
    id: mask
    required property Flickable viewport
    property real fadeDepth: 28
    property real scrollbarGutter: 0
    width: viewport.width
    height: viewport.height
    visible: false
    enabled: false
    Accessible.ignored: true

    readonly property real depth: Math.max(0, Math.min(fadeDepth, height / 4))
    readonly property real overflow: Math.max(0, viewport.contentHeight - height)
    readonly property real offset: Math.max(0, Math.min(overflow, viewport.contentY - viewport.originY))
    readonly property real topStrength: overflow > 0.5 && depth > 0 ? Math.min(1, offset / depth) : 0
    readonly property real bottomStrength: overflow > 0.5 && depth > 0 ? Math.min(1, (overflow - offset) / depth) : 0
    readonly property real edgeRatio: depth / Math.max(1, height)
    readonly property real gutter: Math.min(width, Math.max(0, scrollbarGutter))
    // Shader effects are unavailable with Qt Quick's software scene graph.
    // Retain the original clipped viewport rather than hiding its content.
    readonly property bool active: viewport.visible && width > 0 && height > 0 && depth > 0 && overflow > 0.5
                                   && GraphicsInfo.api !== GraphicsInfo.Software
                                   && GraphicsInfo.api !== GraphicsInfo.Unknown

    layer.enabled: active
    layer.smooth: true

    Rectangle {
        width: Math.max(0, mask.width - mask.gutter)
        height: mask.height
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 1 - mask.topStrength) }
            GradientStop { position: mask.edgeRatio; color: "white" }
            GradientStop { position: 1 - mask.edgeRatio; color: "white" }
            GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 1 - mask.bottomStrength) }
        }
    }
    // Preserve the full opacity of the existing scrollbar and its gutter.
    Rectangle {
        anchors.right: parent.right
        width: mask.gutter
        height: mask.height
        color: "white"
    }

    property Component effect: Component {
        MultiEffect {
            autoPaddingEnabled: false
            maskEnabled: true
            maskSource: mask
            // Use the entire alpha interval for a smooth mask, not a cutout.
            maskThresholdMin: 0.5
            maskSpreadAtMin: 1.0
        }
    }
}
