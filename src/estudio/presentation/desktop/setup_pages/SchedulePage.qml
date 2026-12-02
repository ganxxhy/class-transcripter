import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import "../setup_widgets" as Widgets

ColumnLayout {
    id: stepRoot
    objectName: "setupStepSchedule"
    required property var windowContext
    required property var setupBackend
    required property string headingFont
    required property string buttonFont
    required property string clockFont
    spacing: stepRoot.windowContext.cardSpacing
    Widgets.Card { themeWindow: stepRoot.windowContext;
        Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "doc"; label: "Importar asignaturas y horario con IA" }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Copia el prompt, abre tu IA y adjunta una captura o documento con tu horario. Después pega el JSON que genere para añadir las asignaturas y franjas." }
        Flow {
            Layout.fillWidth: true; spacing: 7
            Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; objectName: "setupCopySchedulePrompt"; text: "Copiar prompt"; primary: true; onClicked: stepRoot.setupBackend.copyPrompt() }
            Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; objectName: "setupViewSchedulePrompt"; text: "Ver prompt"; onClicked: stepRoot.windowContext.requestSchedulePrompt() }
            Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; objectName: "setupOpenChatGPT"; text: "ChatGPT"; symbol: "arrow"; onClicked: Qt.openUrlExternally("https://chatgpt.com/") }
            Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; objectName: "setupOpenClaude"; text: "Claude"; symbol: "arrow"; onClicked: Qt.openUrlExternally("https://claude.ai/") }
        }
        Flow {
            Layout.fillWidth: true; spacing: 7
            Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; objectName: "setupPasteSchedule"; text: "Pegar JSON"; onClicked: stepRoot.windowContext.requestScheduleImport() }
            Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; objectName: "setupImportScheduleFile"; text: "Abrir archivo JSON"; onClicked: stepRoot.setupBackend.importFile() }
        }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: "También puedes crear o editar las asignaturas y el horario manualmente. La importación no elimina lo que ya tienes." }
    }
    Widgets.Card { themeWindow: stepRoot.windowContext;
        Layout.fillWidth: true
        Shared.Section { themeWindow: stepRoot.windowContext; symbol: "book"; label: "Asignaturas" }
        Flow {
            Layout.fillWidth: true; spacing: 7
            Repeater { model: stepRoot.windowContext.form.subjects
                Button {
                    id: subjectChip
                    required property var modelData
                    text: modelData.name; implicitHeight: 34; leftPadding: 12; rightPadding: 12; topPadding: 5; bottomPadding: 5
                    background: Rectangle { radius: 17; color: stepRoot.windowContext.blend(stepRoot.windowContext.surface, Qt.color(subjectChip.modelData.color), subjectChip.hovered ? .25 : .14); border.color: subjectChip.visualFocus ? stepRoot.windowContext.blue : "transparent"; border.width: subjectChip.visualFocus ? 2 : 0 }
                    contentItem: RowLayout {
                        spacing: 7
                        Rectangle { width: 10; height: 10; radius: 5; color: subjectChip.modelData.color }
                        Label { text: subjectChip.text; color: stepRoot.windowContext.ink; font.weight: Font.DemiBold; font.pixelSize: 13; elide: Text.ElideRight; Layout.maximumWidth: 200 }
                    }
                    onClicked: stepRoot.windowContext.editSubject(modelData)
                }
            }
            Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; text: "+ Añadir asignatura"; primary: !stepRoot.windowContext.form.subjects.length; onClicked: stepRoot.windowContext.editSubject(null) }
        }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Pulsa una asignatura para cambiar su nombre o color." }
    }
    Widgets.Card { themeWindow: stepRoot.windowContext;
        id: calendarCard; Layout.fillWidth: true; inset: 14
        property int startHour: { var h=8; for(var i=0;i<stepRoot.windowContext.form.schedule.length;i++) h=Math.min(h,Math.floor(stepRoot.windowContext.form.schedule[i].startMin/60)); return h }
        property int endHour: { var h=20; for(var i=0;i<stepRoot.windowContext.form.schedule.length;i++) h=Math.max(h,Math.ceil(stepRoot.windowContext.form.schedule[i].endMin/60)); return h }
        property int hourHeight: 34
        RowLayout { Layout.fillWidth: true
            Shared.Section { themeWindow: stepRoot.windowContext; symbol: "calendar"; label: "Semana habitual"; Layout.fillWidth: true }
            Widgets.JButton { themeWindow: stepRoot.windowContext; buttonFont: stepRoot.buttonFont; text: "Añadir clase"; primary: true; onClicked: stepRoot.windowContext.editSlot(null) }
        }
        Widgets.Hint { themeWindow: stepRoot.windowContext; text: "Pulsa un hueco libre para añadir una clase, o una franja para editarla." }
        RowLayout { Layout.fillWidth: true; spacing: 3
            Item { Layout.preferredWidth: 40; implicitHeight: 30 }
            Repeater { model: 7
                Rectangle { required property int index; Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 30; radius: 8; color: index===stepRoot.windowContext.form.todayIndex ? stepRoot.windowContext.selectedColor : stepRoot.windowContext.paper
                    Label { anchors.centerIn: parent; text: stepRoot.windowContext.dayNames[index].slice(0,3); color: stepRoot.windowContext.ink; font.weight: Font.DemiBold; font.pixelSize: 12 }
                }
            }
        }
        RowLayout { Layout.fillWidth: true; spacing: 3
            Item { Layout.preferredWidth: 40; Layout.preferredHeight: (calendarCard.endHour-calendarCard.startHour)*calendarCard.hourHeight
                Repeater { model: calendarCard.endHour-calendarCard.startHour
                    Label { required property int index; y: index*calendarCard.hourHeight+4; text: ("0"+(calendarCard.startHour+index)).slice(-2)+":00"; color: stepRoot.windowContext.mute; font.family: stepRoot.clockFont; font.pixelSize: 10 }
                }
            }
            Repeater { model: 7
                Rectangle {
                    id: dayColumn; required property int index; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.preferredHeight: (calendarCard.endHour-calendarCard.startHour)*calendarCard.hourHeight
                    color: index===stepRoot.windowContext.form.todayIndex ? stepRoot.windowContext.blend(stepRoot.windowContext.paper,stepRoot.windowContext.accent,.09) : stepRoot.windowContext.paper; radius: 7; clip: true
                    Repeater { model: calendarCard.endHour-calendarCard.startHour
                        Rectangle { required property int index; width: dayColumn.width; height: 1; y: index*calendarCard.hourHeight; color: stepRoot.windowContext.line }
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: function(mouse) { stepRoot.windowContext.editSlot(null,dayColumn.index,Math.min(23,calendarCard.startHour+Math.floor(mouse.y/calendarCard.hourHeight))) } }
                    Repeater { model: stepRoot.windowContext.form.schedule.filter(function(slot){return slot.dayIndex===dayColumn.index})
                        Button {
                            id: slotButton; required property var modelData
                            x: 2; width: dayColumn.width-4; y: (modelData.startMin-calendarCard.startHour*60)/60*calendarCard.hourHeight+1
                            height: Math.max(12,(modelData.endMin-modelData.startMin)/60*calendarCard.hourHeight-2); padding: 5
                            Accessible.name: modelData.subject+" "+modelData.start+" a "+modelData.end
                            background: Rectangle { radius: 6; color: stepRoot.windowContext.blend(stepRoot.windowContext.surface,Qt.color(slotButton.modelData.color),(stepRoot.windowContext.darkTheme ? .23 : .18) + (slotButton.down ? .08 : slotButton.hovered ? .04 : 0)); border.color: slotButton.visualFocus ? stepRoot.windowContext.blue : "transparent"; border.width: slotButton.visualFocus ? 2 : 0
                                Rectangle { anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom; width: 3; radius: 2; color: slotButton.modelData.color }
                            }
                            contentItem: Label { text: slotButton.modelData.subject; color: stepRoot.windowContext.ink; font.pixelSize: 11; font.weight: Font.DemiBold; elide: Text.ElideRight; wrapMode: Text.Wrap; maximumLineCount: 2; verticalAlignment: Text.AlignVCenter }
                            onClicked: stepRoot.windowContext.editSlot(modelData)
                            ToolTip.visible: hovered; ToolTip.text: modelData.subject+" · "+modelData.start+"–"+modelData.end+(modelData.room?" · "+modelData.room:"")
                        }
                    }
                }
            }
        }
    }
    Widgets.Info { themeWindow: stepRoot.windowContext; symbol: "calendar"; message: stepRoot.windowContext.form.scheduleValid ? "Horario preparado. Podrás activar la escucha automática en el paso siguiente." : "Puedes continuar sin horario. La escucha automática permanecerá desactivada hasta que añadas alguna franja válida." }
}
