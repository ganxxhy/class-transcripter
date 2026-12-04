import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared

RowLayout {
    id: tr
    required property var themeWindow
    required property string buttonFont
    required property var pageBackend
    property var item: ({id:"",key:"",classId:"",title:"",subject:"",date:"",detail:"",duration:"",status:"",type:"",label:"",done:false,color:"#2563EB"})
    property bool compact: false
    property bool boundedPreview: false
    property bool showSubject: true
    spacing: 8
    Shared.JCheck { themeWindow: tr.themeWindow; checked: tr.item.done; enabled: !tr.pageBackend.busy; onClicked: tr.pageBackend.setTask(tr.item.key,checked); Accessible.name: "Completar "+tr.item.title; Layout.alignment: Qt.AlignTop }
    ColumnLayout {
        Layout.fillWidth: true; spacing: 2
        Shared.Body { themeWindow: tr.themeWindow; text: tr.item.title; Layout.fillWidth: true; font.strikeout: tr.item.done; color: tr.item.done ? tr.themeWindow.mute : tr.themeWindow.ink; font.pixelSize: 13; maximumLineCount: tr.boundedPreview ? 2 : 2147483647; elide: tr.boundedPreview ? Text.ElideRight : Text.ElideNone }
        Shared.Small { themeWindow: tr.themeWindow; text: (tr.item.dateBucket === "undated" ? (tr.item.date ? "Sin fecha válida" : "Sin fecha") : (tr.item.date || "Sin fecha"))+(tr.showSubject ? " · "+tr.item.subject : ""); Layout.fillWidth: true; maximumLineCount: tr.boundedPreview ? 1 : 2147483647; elide: tr.boundedPreview ? Text.ElideRight : Text.ElideNone }
        Shared.Small { themeWindow: tr.themeWindow; text: tr.item.detail; visible: !tr.compact && text !== ""; Layout.fillWidth: true }
        TapHandler { acceptedButtons: Qt.LeftButton; onTapped: if(!tr.pageBackend.busy) tr.themeWindow.openClass(tr.item.classId) }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
    }
    Pill { themeWindow: tr.themeWindow; label: tr.item.label; tint: tr.item.type === "examen" ? "#B45309" : "#E0560F"; Layout.alignment: Qt.AlignTop }
    JButton { themeWindow: tr.themeWindow; buttonFont: tr.buttonFont; text: "Ver clase"; visible: !tr.compact; enabled: !tr.pageBackend.busy; onClicked: tr.themeWindow.openClass(tr.item.classId) }
}
