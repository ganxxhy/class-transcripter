import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Shared sidebar presentation. The host supplies state and handles actions;
// the first-run preview has no dependency on the recording engine.
Rectangle {
    id: panel
    required property var paletteData
    property string uiFamily: "Sans Serif"
    property bool quick: true
    property bool preview: false
    property string kind: "idle"
    property string activityLabel: "En espera"
    property string description: ""
    property color dotColor: paletteData.dark ? paletteData.activity[kind].foreground : paletteData.muted
    property string nextClassText: ""
    property string modelText: ""
    property string primaryText: ""
    property string secondaryText: ""
    property bool primaryEnabled: true
    property bool secondaryEnabled: true
    property bool secondaryDanger: false
    readonly property color selectedColor: {
        var a = Qt.color(paletteData.surface), b = Qt.color(paletteData.accent)
        var t = paletteData.dark ? .22 : .13
        return Qt.rgba(a.r+(b.r-a.r)*t, a.g+(b.g-a.g)*t, a.b+(b.b-a.b)*t, 1)
    }
    readonly property bool showDetails: quick && (kind === "idle" || kind === "auto")
    signal primaryRequested()
    signal secondaryRequested()

    implicitHeight: statusContent.implicitHeight + 24
    radius: 14
    color: paletteData.surface

    component StatusLabel : Label {
        color: panel.paletteData.muted
        font.family: panel.uiFamily
        font.pixelSize: 12
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }
    component StatusButton : Button {
        id: action
        property bool primary: false
        property bool subtle: false
        property bool danger: false
        readonly property color buttonFill: !enabled ? panel.paletteData.disabled : primary ? (down ? panel.paletteData.accentPressed : hovered ? panel.paletteData.accentHover : panel.paletteData.accent) : down ? panel.selectedColor : hovered ? panel.paletteData.hover : subtle ? "transparent" : panel.paletteData.paper
        readonly property color buttonInk: !enabled ? panel.paletteData.muted : primary ? panel.paletteData.onAccent : danger ? panel.paletteData.danger : panel.paletteData.ink
        font.family: panel.uiFamily
        font.pixelSize: 13
        font.weight: Font.DemiBold
        padding: 8
        hoverEnabled: !panel.preview
        focusPolicy: panel.preview ? Qt.NoFocus : Qt.StrongFocus
        Accessible.ignored: panel.preview
        opacity: enabled ? 1 : .65
        contentItem: Label {
            text: action.text; color: action.buttonInk; font: action.font
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            textFormat: Text.PlainText
        }
        background: Rectangle {
            radius: 11; color: action.buttonFill
            border.color: action.visualFocus ? panel.paletteData.accentInk : "transparent"
            border.width: action.visualFocus ? 2 : 0
        }
    }
    ColumnLayout {
        id: statusContent
        anchors.fill: parent; anchors.margins: 12; spacing: 6
        RowLayout {
            Layout.fillWidth: true; spacing: 7
            Rectangle { width: 8; height: 8; radius: 4; color: panel.dotColor }
            StatusLabel { text: panel.activityLabel; color: panel.paletteData.ink; font.weight: Font.DemiBold; Layout.fillWidth: true; font.pixelSize: 13 }
        }
        StatusLabel { text: panel.description; Layout.fillWidth: true; maximumLineCount: 2; elide: Text.ElideRight }
        StatusLabel { objectName: "statusNextClass"; visible: panel.showDetails; text: panel.nextClassText; Layout.fillWidth: true; maximumLineCount: 3; elide: Text.ElideRight }
        StatusLabel { objectName: "statusModel"; visible: panel.showDetails; text: panel.modelText; Layout.fillWidth: true; maximumLineCount: 2; elide: Text.ElideRight; font.pixelSize: 11 }
        StatusButton {
            objectName: "statusPrimaryAction"
            text: panel.primaryText; primary: panel.quick && panel.kind === "idle"
            implicitHeight: 32; Layout.fillWidth: true; enabled: panel.primaryEnabled
            onClicked: if (!panel.preview) panel.primaryRequested()
        }
        StatusButton {
            objectName: "statusSecondaryAction"
            visible: panel.quick; text: panel.secondaryText; subtle: true; danger: panel.secondaryDanger
            implicitHeight: 30; Layout.fillWidth: true; font.pixelSize: 12; enabled: panel.secondaryEnabled
            onClicked: if (!panel.preview) panel.secondaryRequested()
        }
    }
    // Preview buttons retain their real appearance but never receive clicks.
    MouseArea { anchors.fill: parent; enabled: panel.preview; visible: panel.preview; cursorShape: Qt.ArrowCursor; scrollGestureEnabled: false; onWheel: function(wheel) { wheel.accepted = false } }
}
