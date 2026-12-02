import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

Rectangle {
    id: cr
    required property var themeWindow
    required property var pageBackend
    required property string buttonFont
    property var item: ({id:"",key:"",classId:"",title:"",subject:"",date:"",detail:"",duration:"",status:"",type:"",label:"",done:false,color:"#2563EB"})
    implicitHeight: Math.max(70, classLayout.implicitHeight+20)
    radius: 12
    color: classHover.hovered ? cr.themeWindow.hoverColor : cr.themeWindow.secondaryColor
    border.width: 0
    HoverHandler { id: classHover; cursorShape: Qt.PointingHandCursor }
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: Qt.PointingHandCursor
        onClicked: function(mouse) {
            if (mouse.button === Qt.LeftButton) { if (!cr.pageBackend.busy) cr.themeWindow.openClass(cr.item.id) }
            else classActions.popup()
        }
    }
    JMenu { themeWindow: cr.themeWindow; id: classActions
        JMenuItem { themeWindow: cr.themeWindow; text: "Abrir clase"; enabled: !cr.pageBackend.busy; onTriggered: cr.themeWindow.openClass(cr.item.id) }
        JMenuItem { themeWindow: cr.themeWindow; text: "Generar resumen"; enabled: !cr.pageBackend.busy && !cr.pageBackend.summarizing && !cr.item.active && !cr.item.processing && !cr.item.ready && cr.item.segments>0 && !!cr.themeWindow.cfg.localSummaries; onTriggered: cr.pageBackend.generateSummary(cr.item.id) }
        JMenuItem { themeWindow: cr.themeWindow; text: "Mover a otra asignatura"; enabled: !cr.pageBackend.busy && !cr.item.active && !cr.item.processing && !(cr.pageBackend.summarizing && cr.pageBackend.summaryTarget===cr.item.id) && cr.themeWindow.dash.subjects.length>0; onTriggered: {cr.themeWindow.requestMoveClass(cr.item.id, cr.item.subjectId)} }
        JMenuItem { themeWindow: cr.themeWindow; text: "Eliminar clase"; enabled: !cr.pageBackend.busy && !cr.item.active && !cr.item.processing && !(cr.pageBackend.summarizing && cr.pageBackend.summaryTarget===cr.item.id); onTriggered: {cr.themeWindow.requestDeletion("class", cr.item.id, -1)} }
    }
    RowLayout {
        id: classLayout
        anchors.fill: parent; anchors.margins: 12; spacing: 12
        Rectangle { width: 4; Layout.fillHeight: true; radius: 2; color: cr.item.color }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 4
            Shared.Body { themeWindow: cr.themeWindow; text: cr.item.title; font.weight: Font.DemiBold; Layout.fillWidth: true }
            Shared.Small { themeWindow: cr.themeWindow; text: cr.item.subject+" · "+cr.item.date+" · "+cr.item.duration; Layout.fillWidth: true }
        }
        Pill { themeWindow: cr.themeWindow; label: cr.themeWindow.classStatus(cr.item); tint: cr.themeWindow.statusTint(label) }
        JButton { themeWindow: cr.themeWindow; buttonFont: cr.buttonFont; objectName: "openClass-" + cr.item.id; text: "Abrir"; symbol: "arrow"; subtle: true; enabled: !cr.pageBackend.busy; onClicked: cr.themeWindow.openClass(cr.item.id) }
        JButton { themeWindow: cr.themeWindow; buttonFont: cr.buttonFont; text: "⋯"; subtle: true; font.pixelSize: 20; Accessible.name: "Acciones de la clase"; Layout.preferredWidth: 38; Layout.preferredHeight: 38; padding: 3; onClicked: classActions.popup(); ToolTip.visible: hovered; ToolTip.text: "Más acciones" }
    }
}
