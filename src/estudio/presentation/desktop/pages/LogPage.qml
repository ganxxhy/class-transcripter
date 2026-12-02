import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared
import "../widgets" as Widgets

ColumnLayout {
    id: logRoot
    required property var windowContext
    required property var pageBackend
    required property string headingFont
    required property string buttonFont
    required property string logFont
    signal reportRequested(string title, string body)
    objectName: "logPageView"
    spacing: logRoot.windowContext.cardSpacing
    property string filter: "all"
    property string selected: ""
    property string selectedLevel: "info"
    property var entries: (logRoot.windowContext.rec.logEntries||[]).filter(function(e){return logRoot.filter==="all" || e.level===logRoot.filter})
    function report(entry) {
        var draft=logRoot.pageBackend.reportDraft(entry)
        if (!draft.title) return
        logRoot.reportRequested(draft.title, draft.body)
    }
    Widgets.PageTitle { themeWindow: logRoot.windowContext; headingFont: logRoot.headingFont; label: "Registro"; description: "Actividad reciente del motor local de grabación y transcripción." }
    Widgets.Card { themeWindow: logRoot.windowContext;
        Layout.fillWidth: true
        RowLayout {
            Layout.fillWidth: true
            Shared.Section { themeWindow: logRoot.windowContext; symbol: "log"; label: "Actividad de esta sesión"; Layout.fillWidth: true }
            Widgets.JButton { themeWindow: logRoot.windowContext; buttonFont: logRoot.buttonFont; text: "Copiar registro"; subtle: true; enabled: !!logRoot.windowContext.rec.logs.length; onClicked: logRoot.pageBackend.copyText(logRoot.windowContext.rec.logs.join("\n")) }
        }
        RowLayout {
            Layout.fillWidth: true
            Repeater { model: [{label:"Todo",value:"all"},{label:"Errores",value:"error"},{label:"Warnings",value:"warning"}]; Widgets.JButton { themeWindow: logRoot.windowContext; buttonFont: logRoot.buttonFont; required property var modelData; text: modelData.label; primary: logRoot.filter===modelData.value; onClicked: {logRoot.filter=modelData.value;logRoot.selected=""} } }
            Item { Layout.fillWidth: true }
            Widgets.JButton { themeWindow: logRoot.windowContext; buttonFont: logRoot.buttonFont; text: "Copiar selección"; subtle: true; enabled: !!logRoot.selected; onClicked: logRoot.pageBackend.copyText(logRoot.selected) }
            Widgets.JButton { themeWindow: logRoot.windowContext; buttonFont: logRoot.buttonFont; objectName: "reportSelectedLog"; text: logRoot.selectedLevel==="warning" ? "Reportar warning" : "Reportar error"; enabled: !!logRoot.selected && logRoot.selectedLevel!=="info"; symbol: "github"; onClicked: logRoot.report(logRoot.selected) }
        }
        Widgets.Empty { themeWindow: logRoot.windowContext; visible: !logRoot.entries.length; label: "No hay mensajes de este tipo." }
        Repeater {
            objectName: "logRows"
            model: logRoot.entries
            Rectangle {
                id: logRow
                required property var modelData
                property bool selected: logRoot.selected===modelData.text
                property color severity: modelData.level==="error" ? logRoot.windowContext.dangerColor : modelData.level==="warning" ? logRoot.windowContext.warningColor : logRoot.windowContext.mute
                Layout.fillWidth: true; radius: 9; implicitHeight: logLine.implicitHeight+20
                color: selected ? logRoot.windowContext.selectedColor : modelData.level==="info" ? (logHover.hovered ? logRoot.windowContext.hoverColor : logRoot.windowContext.paper) : logRoot.windowContext.blend(logRoot.windowContext.surface,severity,logHover.hovered ? .14 : .09)
                HoverHandler { id: logHover; cursorShape: Qt.PointingHandCursor }
                RowLayout {
                    id: logLine; anchors.fill: parent; anchors.margins: 10; spacing: 10
                    Rectangle { width: 4; Layout.fillHeight: true; radius: 2; color: logRow.severity; visible: logRow.modelData.level!=="info" }
                    Shared.Body { themeWindow: logRoot.windowContext; text: logRow.modelData.level==="error" ? "ERROR" : logRow.modelData.level==="warning" ? "WARN" : "INFO"; color: logRow.severity; font.family: logRoot.logFont; font.pixelSize: 11; Layout.preferredWidth: 48 }
                    Shared.Body { themeWindow: logRoot.windowContext; text: logRow.modelData.text; color: logRow.modelData.level==="info" ? logRoot.windowContext.ink : logRow.severity; font.family: logRoot.logFont; font.pixelSize: 12; Layout.fillWidth: true }
                }
                MouseArea { anchors.fill: parent; acceptedButtons: Qt.LeftButton | Qt.RightButton; cursorShape: Qt.PointingHandCursor; onClicked: function(mouse) { logRoot.selected=logRow.modelData.text; logRoot.selectedLevel=logRow.modelData.level; if (mouse.button===Qt.RightButton) logMenu.popup() } }
                Widgets.JMenu { themeWindow: logRoot.windowContext; id: logMenu
                    Widgets.JMenuItem { themeWindow: logRoot.windowContext; text: "Copiar mensaje"; onTriggered: logRoot.pageBackend.copyText(logRow.modelData.text) }
                    Widgets.JMenuItem { themeWindow: logRoot.windowContext; text: logRow.modelData.level==="warning" ? "Reportar warning" : "Reportar error"; enabled: logRow.modelData.level!=="info"; onTriggered: logRoot.report(logRow.modelData.text) }
                }
            }
        }
    }
}
