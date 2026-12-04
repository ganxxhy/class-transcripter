import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import "../widgets" as Widgets

ColumnLayout {
    id: scheduleRoot
    objectName: "schedulePageView"
    required property var windowContext
    required property var pageBackend
    required property string headingFont
    required property string buttonFont
    required property string clockFont
    spacing: scheduleRoot.windowContext.cardSpacing
    property int startHour: {
        var h=8
        for(var i=0;i<scheduleRoot.windowContext.dash.schedule.length;i++)h=Math.min(h,Math.floor(scheduleRoot.windowContext.dash.schedule[i].startMin/60))
        return h
    }
    property int endHour: {
        var h=20
        for(var i=0;i<scheduleRoot.windowContext.dash.schedule.length;i++)h=Math.max(h,Math.ceil(scheduleRoot.windowContext.dash.schedule[i].endMin/60))
        return h
    }
    property int hourHeight: 40
    property int selectedDay: scheduleRoot.windowContext.dash.todayIndex
    function forDay(d) { return scheduleRoot.windowContext.dash.schedule.filter(function(x){return x.dayIndex===d}) }
    Widgets.PageTitle { themeWindow: scheduleRoot.windowContext; headingFont: scheduleRoot.headingFont; label: "Horario"; description: "Organiza tu semana. La grabación automática sigue estas franjas."
        backVisible: !!scheduleRoot.windowContext.contextOrigin; backEnabled: !scheduleRoot.windowContext.contextOrigin || !scheduleRoot.windowContext.contextOrigin.classId || !scheduleRoot.pageBackend.busy
        backLabel: scheduleRoot.windowContext.contextOrigin ? "Volver a " + scheduleRoot.windowContext.contextOrigin.page.toLowerCase() : "Volver"; onBackRequested: scheduleRoot.windowContext.backFromContext() }
    Widgets.Card { themeWindow: scheduleRoot.windowContext; Layout.fillWidth: true; inset: 14
        RowLayout {
            Layout.fillWidth: true
            Shared.Section { themeWindow: scheduleRoot.windowContext; symbol: "calendar"; label: "Semana habitual"; Layout.fillWidth: true }
            Widgets.JButton { themeWindow: scheduleRoot.windowContext; buttonFont: scheduleRoot.buttonFont; text: "Importar JSON"; enabled: scheduleRoot.windowContext.canEdit; onClicked: scheduleRoot.windowContext.requestScheduleImport() }
            Widgets.JButton { themeWindow: scheduleRoot.windowContext; buttonFont: scheduleRoot.buttonFont; objectName: "addScheduleSlot"; text: "Añadir clase"; primary: true; enabled: scheduleRoot.windowContext.canEdit; onClicked: scheduleRoot.windowContext.scheduleDialogFor(null) }
        }
        Shared.Small { themeWindow: scheduleRoot.windowContext; text: "Pulsa una franja para editarla, o haz clic derecho para ver sus acciones. Pulsa un hueco libre para añadir una clase."; Layout.fillWidth: true }
        RowLayout {
            Layout.fillWidth: true; spacing: 3
            Item { Layout.preferredWidth: 48; height: 30 }
            Repeater {
                model: 7
                Rectangle {
                    required property int index; Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 32; radius: 8
                    color: index===scheduleRoot.windowContext.dash.todayIndex ? scheduleRoot.windowContext.selectedColor : scheduleRoot.windowContext.paper
                    Label { anchors.centerIn: parent; text: scheduleRoot.windowContext.dayNames[index].slice(0,3); color: scheduleRoot.windowContext.ink; font.weight: Font.DemiBold; font.pixelSize: 12 }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 3
            Item {
                Layout.preferredWidth: 48; Layout.preferredHeight: (scheduleRoot.endHour-scheduleRoot.startHour)*scheduleRoot.hourHeight
                Repeater {
                    model: scheduleRoot.endHour-scheduleRoot.startHour
                    Label { required property int index; y: index*scheduleRoot.hourHeight+4; text: ("0"+(scheduleRoot.startHour+index)).slice(-2)+":00"; color: scheduleRoot.windowContext.mute; font.family: scheduleRoot.clockFont; font.pixelSize: 11 }
                }
            }
            Repeater {
                model: 7
                Rectangle {
                    id: dayColumn
                    required property int index
                    Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.preferredHeight: (scheduleRoot.endHour-scheduleRoot.startHour)*scheduleRoot.hourHeight
                    color: index===scheduleRoot.windowContext.dash.todayIndex ? scheduleRoot.windowContext.blend(scheduleRoot.windowContext.paper,scheduleRoot.windowContext.accent,.09) : scheduleRoot.windowContext.paper; radius: 7; clip: true
                    Repeater {
                        model: scheduleRoot.endHour-scheduleRoot.startHour
                        Rectangle { required property int index; width: dayColumn.width; height: 1; y: index*scheduleRoot.hourHeight; color: scheduleRoot.windowContext.line }
                    }
                    MouseArea { anchors.fill: parent; enabled: scheduleRoot.windowContext.canEdit; cursorShape: Qt.PointingHandCursor; onClicked: function(mouse) {
                        var min=Math.min(23*60,Math.max(0,scheduleRoot.startHour*60+Math.floor(mouse.y/scheduleRoot.hourHeight)*60))
                        scheduleRoot.windowContext.requestScheduleAt(dayColumn.index, min)
                    } }
                    Repeater {
                        model: scheduleRoot.forDay(dayColumn.index)
                        Button {
                            id: slotButton
                            required property var modelData
                            x: 2; width: dayColumn.width-4
                            y: (modelData.startMin-scheduleRoot.startHour*60)/60*scheduleRoot.hourHeight+1
                            height: Math.max(12,(modelData.endMin-modelData.startMin)/60*scheduleRoot.hourHeight-2)
                            padding: 5; text: modelData.subject
                            Accessible.name: modelData.subject+" "+modelData.start+" a "+modelData.end
                            background: Rectangle { radius: 6; color: scheduleRoot.windowContext.blend(scheduleRoot.windowContext.surface,Qt.color(slotButton.modelData.color),(scheduleRoot.windowContext.darkTheme ? .23 : .18) + (slotButton.down ? .08 : slotButton.hovered ? .04 : 0)); border.color: slotButton.visualFocus ? scheduleRoot.windowContext.blue : "transparent"; border.width: slotButton.visualFocus ? 2 : 0; Rectangle { anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom; width: 3; radius: 2; color: slotButton.modelData.color } }
                            contentItem: Label { text: slotButton.modelData.subject; color: scheduleRoot.windowContext.ink; font.pixelSize: 11; font.weight: Font.DemiBold; elide: Text.ElideRight; wrapMode: Text.Wrap; maximumLineCount: 2; verticalAlignment: Text.AlignVCenter }
                            onClicked: {scheduleRoot.selectedDay=dayColumn.index; if(scheduleRoot.windowContext.canEdit) scheduleRoot.windowContext.scheduleDialogFor(modelData); else slotMenu.popup()}
                            TapHandler { acceptedButtons: Qt.RightButton; onTapped: slotMenu.popup() }
                            Widgets.JMenu { themeWindow: scheduleRoot.windowContext; id: slotMenu
                                Widgets.JMenuItem { themeWindow: scheduleRoot.windowContext; text: scheduleRoot.windowContext.rec.active ? "Cambiar a esta asignatura" : "Grabar esta asignatura"; enabled: !scheduleRoot.pageBackend.busy && (scheduleRoot.windowContext.rec.active || scheduleRoot.windowContext.canStart); onTriggered: scheduleRoot.windowContext.startForSubject(slotButton.modelData.subjectId) }
                                Widgets.JMenuItem { themeWindow: scheduleRoot.windowContext; text: "Editar franja"; enabled: scheduleRoot.windowContext.canEdit; onTriggered: scheduleRoot.windowContext.scheduleDialogFor(slotButton.modelData) }
                                Widgets.JMenuItem { themeWindow: scheduleRoot.windowContext; text: "Eliminar franja"; enabled: scheduleRoot.windowContext.canEdit; onTriggered: {scheduleRoot.windowContext.requestDeletion("slot", "", slotButton.modelData.index)} }
                            }
                            ToolTip.visible: hovered
                            ToolTip.text: modelData.subject+" · "+modelData.start+"–"+modelData.end+(modelData.room?" · "+modelData.room:"")
                        }
                    }
                    Rectangle { visible: dayColumn.index===scheduleRoot.windowContext.dash.todayIndex && scheduleRoot.windowContext.dash.nowMin>=scheduleRoot.startHour*60 && scheduleRoot.windowContext.dash.nowMin<scheduleRoot.endHour*60; x: 0; width: dayColumn.width; height: 2; color: scheduleRoot.windowContext.sun; y: (scheduleRoot.windowContext.dash.nowMin-scheduleRoot.startHour*60)/60*scheduleRoot.hourHeight }
                }
            }
        }
    }
    Widgets.Card { themeWindow: scheduleRoot.windowContext; Layout.fillWidth: true
        RowLayout {
            Layout.fillWidth: true
            Shared.Section { themeWindow: scheduleRoot.windowContext; symbol: "calendar"; label: "Franjas de clase"; Layout.fillWidth: true }
            Shared.JCombo { themeWindow: scheduleRoot.windowContext; model: scheduleRoot.windowContext.dayNames; currentIndex: scheduleRoot.selectedDay; onActivated: scheduleRoot.selectedDay=currentIndex }
        }
        Widgets.Empty { themeWindow: scheduleRoot.windowContext; visible: !scheduleRoot.forDay(scheduleRoot.selectedDay).length; label: "No hay clases programadas para este día." }
        Repeater {
            model: scheduleRoot.forDay(scheduleRoot.selectedDay)
            RowLayout {
                required property var modelData; Layout.fillWidth: true
                Widgets.ScheduleRow { themeWindow: scheduleRoot.windowContext; pageBackend: scheduleRoot.pageBackend; clockFont: scheduleRoot.clockFont; slot: modelData; Layout.fillWidth: true }
                Widgets.JButton { themeWindow: scheduleRoot.windowContext; buttonFont: scheduleRoot.buttonFont; text: "Editar"; enabled: scheduleRoot.windowContext.canEdit; onClicked: scheduleRoot.windowContext.scheduleDialogFor(modelData) }
                Widgets.JButton { themeWindow: scheduleRoot.windowContext; buttonFont: scheduleRoot.buttonFont; text: "Quitar"; danger: true; enabled: scheduleRoot.windowContext.canEdit; onClicked: {scheduleRoot.windowContext.requestDeletion("slot", "", modelData.index)} }
            }
        }
    }
    Widgets.Card { themeWindow: scheduleRoot.windowContext; Layout.fillWidth: true
        RowLayout {
            Layout.fillWidth: true
            Shared.Section { themeWindow: scheduleRoot.windowContext; symbol: "book"; label: "Asignaturas"; Layout.fillWidth: true }
            Widgets.JButton { themeWindow: scheduleRoot.windowContext; buttonFont: scheduleRoot.buttonFont; text: "Añadir"; enabled: scheduleRoot.windowContext.canEdit; onClicked: scheduleRoot.windowContext.subjectDialogFor(null) }
        }
        Widgets.Empty { themeWindow: scheduleRoot.windowContext; visible: !scheduleRoot.windowContext.dash.subjects.length; label: "Crea una asignatura para empezar a organizar tu horario." }
        Repeater {
            model: scheduleRoot.windowContext.dash.subjects
            RowLayout {
                required property var modelData; Layout.fillWidth: true
                Rectangle { width: 11; height: 11; radius: 5; color: modelData.color }
                Shared.Body { themeWindow: scheduleRoot.windowContext; text: modelData.name; Layout.fillWidth: true }
                Widgets.JButton { themeWindow: scheduleRoot.windowContext; buttonFont: scheduleRoot.buttonFont; text: "Editar"; enabled: scheduleRoot.windowContext.canEdit; onClicked: scheduleRoot.windowContext.subjectDialogFor(modelData) }
                Widgets.JButton { themeWindow: scheduleRoot.windowContext; buttonFont: scheduleRoot.buttonFont; text: "Quitar"; danger: true; enabled: scheduleRoot.windowContext.canEdit; onClicked: {scheduleRoot.windowContext.requestDeletion("subject", modelData.id, -1)} }
            }
        }
    }
}
