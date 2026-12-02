import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import "../widgets" as Widgets

ColumnLayout {
    id: homeRoot
    required property var windowContext
    required property var pageBackend
    required property string headingFont
    required property string buttonFont
    required property string clockFont
    spacing: homeRoot.windowContext.cardSpacing
    Widgets.PageTitle { themeWindow: homeRoot.windowContext; headingFont: homeRoot.headingFont; label: homeRoot.windowContext.dash.greeting+(homeRoot.windowContext.dash.name ? ", "+homeRoot.windowContext.dash.name.split(" ")[0] : ""); description: homeRoot.windowContext.countLabel(homeRoot.windowContext.dash.today.length, "clase en tu horario de hoy", "clases en tu horario de hoy")+" · "+(homeRoot.windowContext.dash.pending.length ? homeRoot.windowContext.countLabel(homeRoot.windowContext.dash.pending.length, "tarea o examen pendiente", "tareas y exámenes pendientes") : "Sin tareas ni exámenes pendientes")+"." }
    Widgets.Card { themeWindow: homeRoot.windowContext; visible: !homeRoot.pageBackend.busy && (!homeRoot.windowContext.dash.name || !homeRoot.windowContext.dash.schedule.length || homeRoot.windowContext.cfg.localSummaries === false)
        Layout.fillWidth: true
        Shared.Section { themeWindow: homeRoot.windowContext; symbol: "settings"; label: "Completa tu configuración" }
        RowLayout {
            Layout.fillWidth: true
            Shared.Small { themeWindow: homeRoot.windowContext; Layout.fillWidth: true; text: [!homeRoot.windowContext.dash.name ? "Perfil" : "", !homeRoot.windowContext.dash.schedule.length ? "Horario" : "", homeRoot.windowContext.cfg.localSummaries === false ? "Proveedor de IA (opcional)" : ""].filter(function(t){return t !== ""}).join(" · ") }
            Widgets.JButton { themeWindow: homeRoot.windowContext; buttonFont: homeRoot.buttonFont; text: "Abrir asistente"; enabled: homeRoot.windowContext.canEdit && !homeRoot.windowContext.rec.loading; onClicked: homeRoot.pageBackend.requestSetup() }
        }
    }

    GridLayout {
        id: homeOverview
        objectName: "homeOverview"
        Layout.fillWidth: true
        readonly property bool wide: width >= 820
        columns: wide ? 2 : 1
        rowSpacing: homeRoot.windowContext.cardSpacing
        columnSpacing: homeRoot.windowContext.cardSpacing
        Widgets.Card { themeWindow: homeRoot.windowContext; id: journeyCard
            objectName: "homeJourneyCard"
            Layout.fillWidth: true; Layout.preferredWidth: 1
            Layout.alignment: Qt.AlignTop
            // Both columns fill the shared row. Only the content area
            // absorbs extra space; the chart retains its proportions.
            Layout.fillHeight: homeOverview.wide
            Shared.Section { themeWindow: homeRoot.windowContext; symbol: "chart"; label: "Tu jornada"; caption: homeRoot.windowContext.dash.timeLabel; Layout.fillWidth: true }
            Item {
                objectName: "homeJourneyContentArea"
                Layout.fillWidth: true; Layout.fillHeight: true
                implicitHeight: journeyContent.implicitHeight
                implicitWidth: journeyContent.implicitWidth
                Layout.minimumHeight: implicitHeight
                ColumnLayout {
                    id: journeyContent
                    objectName: "homeJourneyContent"
                    width: parent.width; height: implicitHeight
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 13
                    Widgets.DayArc { themeWindow: homeRoot.windowContext; clockFont: homeRoot.clockFont; objectName: "homeDayArc"; slots: homeRoot.windowContext.dash.today; currentMinute: homeRoot.windowContext.dash.nowMin }
                    Rectangle {
                        objectName: "homeJourneyDivider"
                        Layout.fillWidth: true; Layout.leftMargin: 8; Layout.rightMargin: 8
                        Layout.topMargin: 2; Layout.bottomMargin: 2
                        implicitHeight: 1; color: homeRoot.windowContext.line; opacity: .45
                    }
                    Shared.Head { themeWindow: homeRoot.windowContext; headingFont: homeRoot.headingFont; objectName: "homeJourneyTitle"
                        Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 24
                        text: homeRoot.windowContext.activelyRecording && homeRoot.windowContext.rec.subject ? "Grabando "+homeRoot.windowContext.rec.subject : homeRoot.windowContext.dash.current.subject ? "Ahora toca "+homeRoot.windowContext.dash.current.subject : homeRoot.windowContext.dash.upcoming.subject ? "Próxima: "+homeRoot.windowContext.dash.upcoming.subject : homeRoot.windowContext.dash.today.length ? "Jornada finalizada" : "Tu día está libre"
                    }
                    Shared.Small { themeWindow: homeRoot.windowContext; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                        text: homeRoot.windowContext.dash.current.subject ? "Hasta las "+homeRoot.windowContext.dash.current.end+(homeRoot.windowContext.dash.current.room ? " · "+homeRoot.windowContext.dash.current.room : "") : homeRoot.windowContext.dash.upcoming.subject ? "A las "+homeRoot.windowContext.dash.upcoming.start+(homeRoot.windowContext.dash.upcoming.room ? " · "+homeRoot.windowContext.dash.upcoming.room : "") : homeRoot.windowContext.dash.nextClass && homeRoot.windowContext.dash.nextClass.subject ? "Próxima clase: "+homeRoot.windowContext.dash.nextClass.dayText+" · "+homeRoot.windowContext.dash.nextClass.start+" · "+homeRoot.windowContext.dash.nextClass.subject : "No hay más clases programadas."
                    }
                    ColumnLayout {
                        id: journeyProgress
                        objectName: "homeJourneyProgress"
                        Layout.fillWidth: true; spacing: 5
                        visible: homeRoot.windowContext.dash.today.length > 0
                        readonly property int finished: homeRoot.windowContext.dash.today.filter(function(slot) { return slot.endMin <= homeRoot.windowContext.dash.nowMin }).length
                        RowLayout {
                            Layout.fillWidth: true
                            Shared.Small { themeWindow: homeRoot.windowContext; text: "Franjas finalizadas"; Layout.fillWidth: true }
                            Shared.Small { themeWindow: homeRoot.windowContext; text: journeyProgress.finished+" / "+homeRoot.windowContext.dash.today.length }
                        }
                        ProgressBar {
                            objectName: "homeJourneyProgressBar"
                            Layout.fillWidth: true; from: 0; to: Math.max(1, homeRoot.windowContext.dash.today.length)
                            value: journeyProgress.finished; implicitHeight: 7; padding: 0
                            Accessible.name: "Franjas del horario finalizadas"
                            background: Rectangle { radius: 4; color: homeRoot.windowContext.line }
                            contentItem: Item { Rectangle { width: parent.width * journeyProgress.finished / Math.max(1, homeRoot.windowContext.dash.today.length); height: parent.height; radius: 4; color: homeRoot.windowContext.accent } }
                        }
                    }
                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        Widgets.JButton { themeWindow: homeRoot.windowContext; buttonFont: homeRoot.buttonFont; primary: true; text: homeRoot.windowContext.rec.active ? "Ver grabación" : "Graba una clase"; enabled: homeRoot.windowContext.rec.active || homeRoot.windowContext.canStart; symbol: homeRoot.windowContext.rec.active ? "" : "mic"; onClicked: { if(homeRoot.windowContext.rec.active) homeRoot.windowContext.navigate("Grabaciones"); else homeRoot.windowContext.beginRecording() } }
                        Widgets.JButton { themeWindow: homeRoot.windowContext; buttonFont: homeRoot.buttonFont; text: "Horario"; symbol: "calendar"; onClicked: homeRoot.windowContext.navigate("Horario") }
                    }
                    Shared.Small { themeWindow: homeRoot.windowContext; visible: !homeRoot.windowContext.rec.active && !homeRoot.windowContext.rec.modelReady; text: homeRoot.windowContext.rec.loading ? "Preparando el modelo de voz…" : "El modelo de voz no está listo. Revisa Grabaciones."; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter }
                }
            }
        }
        ColumnLayout {
            objectName: "homeAgendaColumn"
            Layout.fillWidth: true; Layout.preferredWidth: 1
            Layout.fillHeight: homeOverview.wide
            Layout.alignment: Qt.AlignTop
            spacing: homeRoot.windowContext.cardSpacing
            Widgets.Card { themeWindow: homeRoot.windowContext; objectName: "homeScheduleCard"
                Layout.fillWidth: true; Layout.fillHeight: homeOverview.wide; inset: 16
                Shared.Section { themeWindow: homeRoot.windowContext; symbol: "calendar"; label: "Clases de hoy"; caption: homeRoot.windowContext.dash.today.length ? String(homeRoot.windowContext.dash.today.length) : "" }
                Widgets.Empty { themeWindow: homeRoot.windowContext; visible: !homeRoot.windowContext.dash.today.length; label: "No tienes clases en el horario de hoy." }
                Repeater {
                    objectName: "homeSchedulePreview"
                    model: homeRoot.windowContext.dash.today.slice(0,5)
                    ColumnLayout { required property var modelData; Layout.fillWidth: true; spacing: 7; Widgets.ScheduleRow { themeWindow: homeRoot.windowContext; pageBackend: homeRoot.pageBackend; clockFont: homeRoot.clockFont; slot: modelData; boundedPreview: true; Layout.fillWidth: true } Widgets.Separator { themeWindow: homeRoot.windowContext } }
                }
                Shared.Small { themeWindow: homeRoot.windowContext; visible: homeRoot.windowContext.dash.today.length > 5; text: "+"+(homeRoot.windowContext.dash.today.length-5)+" franjas en el horario completo"; Layout.fillWidth: true }
                Widgets.JButton { themeWindow: homeRoot.windowContext; buttonFont: homeRoot.buttonFont; text: "Ver horario completo"; Layout.alignment: Qt.AlignRight; onClicked: homeRoot.windowContext.navigate("Horario") }
            }
            Widgets.Card { themeWindow: homeRoot.windowContext; objectName: "homePendingCard"
                Layout.fillWidth: true; Layout.fillHeight: homeOverview.wide; inset: 16
                Shared.Section { themeWindow: homeRoot.windowContext; symbol: "check"; label: "Tareas y exámenes"; caption: homeRoot.windowContext.dash.pending.length ? String(homeRoot.windowContext.dash.pending.length) : "" }
                Widgets.Empty { themeWindow: homeRoot.windowContext; visible: !homeRoot.windowContext.dash.pending.length; label: "No tienes entregas ni exámenes pendientes." }
                Repeater { objectName: "homePendingPreview"; model: homeRoot.windowContext.dash.pending.slice(0,2); Widgets.TaskRow { themeWindow: homeRoot.windowContext; pageBackend: homeRoot.pageBackend; buttonFont: homeRoot.buttonFont; required property var modelData; item: modelData; compact: true; boundedPreview: true; Layout.fillWidth: true } }
                Shared.Small { themeWindow: homeRoot.windowContext; visible: homeRoot.windowContext.dash.pending.length > 2; text: "+"+(homeRoot.windowContext.dash.pending.length-2)+" pendientes en sus secciones"; Layout.fillWidth: true }
                RowLayout {
                    Layout.alignment: Qt.AlignRight
                    Widgets.JButton { themeWindow: homeRoot.windowContext; buttonFont: homeRoot.buttonFont; text: "Ver tareas"; onClicked: homeRoot.windowContext.navigate("Tareas") }
                    Widgets.JButton { themeWindow: homeRoot.windowContext; buttonFont: homeRoot.buttonFont; text: "Ver exámenes"; onClicked: homeRoot.windowContext.navigate("Exámenes") }
                }
            }
        }
    }
    GridLayout {
        objectName: "homeQuickActions"
        Layout.fillWidth: true; columns: homeOverview.wide ? 4 : 2
        rowSpacing: 9; columnSpacing: 9
        Widgets.JButton { themeWindow: homeRoot.windowContext; buttonFont: homeRoot.buttonFont; quickAction: true; text: homeRoot.windowContext.rec.active ? "Ver grabación" : "Graba una clase"; enabled: homeRoot.windowContext.rec.active || homeRoot.windowContext.canStart; symbol: "mic"; Layout.fillWidth: true; Layout.preferredWidth: 1; onClicked: { if(homeRoot.windowContext.rec.active) homeRoot.windowContext.navigate("Grabaciones"); else homeRoot.windowContext.beginRecording() } }
        Widgets.JButton { themeWindow: homeRoot.windowContext; buttonFont: homeRoot.buttonFont; quickAction: true; text: "Resume apuntes"; symbol: "doc"; Layout.fillWidth: true; Layout.preferredWidth: 1; onClicked: homeRoot.windowContext.navigate("Clases") }
        Widgets.JButton { themeWindow: homeRoot.windowContext; buttonFont: homeRoot.buttonFont; quickAction: true; text: "Añade tu horario"; symbol: "calendar"; Layout.fillWidth: true; Layout.preferredWidth: 1; onClicked: homeRoot.windowContext.navigate("Horario") }
        Widgets.JButton { themeWindow: homeRoot.windowContext; buttonFont: homeRoot.buttonFont; quickAction: true; text: "GitHub"; symbol: "github"; Layout.fillWidth: true; Layout.preferredWidth: 1; onClicked: Qt.openUrlExternally("https://github.com/ganxxhy/class-transcripter") }
    }
    Widgets.Card { themeWindow: homeRoot.windowContext; Layout.fillWidth: true
        Shared.Section { themeWindow: homeRoot.windowContext; symbol: "book"; label: "Últimas clases"; caption: homeRoot.windowContext.countLabel(homeRoot.windowContext.dash.readyCount, "resumen disponible", "resúmenes disponibles") }
        Widgets.Empty { themeWindow: homeRoot.windowContext; visible: !homeRoot.windowContext.dash.classes.length; label: "Tus grabaciones y apuntes aparecerán aquí cuando grabes una clase." }
        Repeater { model: homeRoot.windowContext.dash.classes.slice(0,3); Widgets.ClassRow { themeWindow: homeRoot.windowContext; pageBackend: homeRoot.pageBackend; buttonFont: homeRoot.buttonFont; required property var modelData; item: modelData; Layout.fillWidth: true } }
    }
}
