import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

RowLayout {
    id: sr
    required property var themeWindow
    required property var pageBackend
    required property string clockFont
    property var slot: ({start:"",end:"",subject:"",room:"",color:"#2563EB"})
    property bool boundedPreview: false
    spacing: 9
    Label { text: sr.slot.start; font.family: sr.clockFont; font.pixelSize: 12; color: sr.themeWindow.mute; Layout.preferredWidth: 49 }
    Rectangle { width: 8; height: 8; radius: 4; color: sr.slot.color }
    ColumnLayout {
        Layout.fillWidth: true; spacing: 1
        Shared.Body { themeWindow: sr.themeWindow; text: sr.slot.subject; font.pixelSize: 13; Layout.fillWidth: true; maximumLineCount: 2; elide: Text.ElideRight }
        Shared.Small { themeWindow: sr.themeWindow; text: sr.slot.end+(sr.slot.room ? " · "+sr.slot.room : ""); Layout.fillWidth: true; maximumLineCount: sr.boundedPreview ? 1 : 2147483647; elide: Text.ElideRight }
    }
    Pill { themeWindow: sr.themeWindow; label: sr.slot.status || ""; visible: label !== ""; tint: sr.themeWindow.statusTint(label) }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    TapHandler { acceptedButtons: Qt.LeftButton; onTapped: { if (sr.themeWindow.canEdit) sr.themeWindow.scheduleDialogFor(sr.slot); else slotActions.popup() } }
    TapHandler { acceptedButtons: Qt.RightButton; onTapped: slotActions.popup() }
    JMenu { themeWindow: sr.themeWindow; id: slotActions
        JMenuItem { themeWindow: sr.themeWindow; text: sr.themeWindow.rec.active ? "Cambiar a esta asignatura" : "Grabar esta asignatura"; enabled: !sr.pageBackend.busy && (sr.themeWindow.rec.active || sr.themeWindow.canStart) && !!sr.slot.subjectId; onTriggered: sr.themeWindow.startForSubject(sr.slot.subjectId) }
        JMenuItem { themeWindow: sr.themeWindow; text: "Editar franja"; enabled: sr.themeWindow.canEdit; onTriggered: sr.themeWindow.scheduleDialogFor(sr.slot) }
        JMenuItem { themeWindow: sr.themeWindow; text: "Eliminar franja"; enabled: sr.themeWindow.canEdit; onTriggered: {sr.themeWindow.requestDeletion("slot", "", sr.slot.index)} }
    }
}
