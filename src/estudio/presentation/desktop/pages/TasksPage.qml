import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared
import "../widgets" as Widgets

ColumnLayout {
    id: taskRoot
    required property var windowContext
    required property var pageBackend
    required property string headingFont
    required property string buttonFont
    objectName: "taskOverview"
    spacing: taskRoot.windowContext.cardSpacing
    readonly property bool exams: taskRoot.windowContext.page === "Exámenes"
    property string selectedGroup: ""
    property int statusIndex: 0
    property int dateIndex: 0
    readonly property var allGroups: taskRoot.windowContext.dash.taskGroups || []
    readonly property var groupOptions: [{key:"", name:"Todas las asignaturas"}].concat(allGroups)
    readonly property int groupIndex: Math.max(0, taskRoot.windowContext.idx(groupOptions, selectedGroup, "key"))
    readonly property var categoryItems: allGroups.reduce(function(result, group) {
        return result.concat(taskRoot.exams ? group.exams : group.tasks)
    }, [])
    readonly property int pendingCount: categoryItems.filter(function(item) { return !item.done }).length
    readonly property int completedCount: categoryItems.length - pendingCount
    readonly property var visibleGroups: allGroups.map(function(group) {
        var items = (taskRoot.exams ? group.exams : group.tasks).filter(function(item) {
            var statusMatch = taskRoot.statusIndex === 2 || (taskRoot.statusIndex === 1 ? item.done : !item.done)
            var bucket = item.dateBucket
            var dateMatch = taskRoot.dateIndex === 0 || (taskRoot.dateIndex === 1 && bucket === "today") ||
                (taskRoot.dateIndex === 2 && (bucket === "today" || bucket === "week")) ||
                (taskRoot.dateIndex === 3 && bucket === "past") || (taskRoot.dateIndex === 4 && bucket === "undated")
            return statusMatch && dateMatch
        })
        return {key:group.key, name:group.name, color:group.color, items:items}
    }).filter(function(group) { return group.items.length > 0 && (taskRoot.groupIndex === 0 || group.key === taskRoot.selectedGroup) })
    readonly property int visibleCount: visibleGroups.reduce(function(total, group) { return total + group.items.length }, 0)
    function resetFilters() { selectedGroup = ""; statusIndex = 0; dateIndex = 0 }
    onExamsChanged: resetFilters()
    onAllGroupsChanged: if (selectedGroup && taskRoot.windowContext.idx(allGroups, selectedGroup, "key") < 0) selectedGroup = ""
    Widgets.PageTitle { themeWindow: taskRoot.windowContext; headingFont: taskRoot.headingFont; label: taskRoot.windowContext.page; description: taskRoot.exams ? "Consulta las pruebas y exámenes detectados en los resúmenes de tus clases." : "Organiza las entregas, trabajos, fechas y avisos extraídos de tus clases." }
    Widgets.Card { themeWindow: taskRoot.windowContext;
        Layout.fillWidth: true; Layout.minimumWidth: 0
        Shared.Section { themeWindow: taskRoot.windowContext;
            symbol: taskRoot.exams ? "check" : "list"
            label: taskRoot.windowContext.countLabel(taskRoot.pendingCount, taskRoot.exams ? "examen pendiente" : "tarea pendiente", taskRoot.exams ? "exámenes pendientes" : "tareas pendientes")
            caption: taskRoot.completedCount ? taskRoot.windowContext.countLabel(taskRoot.completedCount, taskRoot.exams ? "completado" : "completada", taskRoot.exams ? "completados" : "completadas") : ""
        }
        GridLayout {
            Layout.fillWidth: true
            columns: width >= 660 ? 3 : 1
            columnSpacing: 12; rowSpacing: 8
            ColumnLayout {
                Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.preferredWidth: 1; spacing: 4
                Shared.Small { themeWindow: taskRoot.windowContext; text: "Asignatura" }
                Shared.JCombo { themeWindow: taskRoot.windowContext;
                    objectName: "taskSubjectPicker"
                    Layout.fillWidth: true; Layout.minimumWidth: 0
                    model: taskRoot.groupOptions.map(function(group) { return group.name })
                    currentIndex: taskRoot.groupIndex
                    Accessible.name: "Filtrar por asignatura"
                    onActivated: function(index) { taskRoot.selectedGroup = taskRoot.groupOptions[index].key }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.preferredWidth: 1; spacing: 4
                Shared.Small { themeWindow: taskRoot.windowContext; text: "Estado" }
                Shared.JCombo { themeWindow: taskRoot.windowContext;
                    objectName: "taskStatusPicker"
                    Layout.fillWidth: true; Layout.minimumWidth: 0
                    model: taskRoot.exams ? ["Pendientes", "Completados", "Todos"] : ["Pendientes", "Completadas", "Todas"]
                    currentIndex: taskRoot.statusIndex
                    Accessible.name: "Filtrar por estado"
                    onActivated: function(index) { taskRoot.statusIndex = index }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.preferredWidth: 1; spacing: 4
                Shared.Small { themeWindow: taskRoot.windowContext; text: "Fecha" }
                Shared.JCombo { themeWindow: taskRoot.windowContext;
                    objectName: "taskDatePicker"
                    Layout.fillWidth: true; Layout.minimumWidth: 0
                    model: ["Cualquier fecha", "Hoy", "Próximos 7 días", "Fechas pasadas", "Sin fecha"]
                    currentIndex: taskRoot.dateIndex
                    Accessible.name: "Filtrar por fecha"
                    onActivated: function(index) { taskRoot.dateIndex = index }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Shared.Small { themeWindow: taskRoot.windowContext; Layout.fillWidth: true; text: taskRoot.windowContext.countLabel(taskRoot.visibleCount, "resultado", "resultados") }
            Widgets.JButton { themeWindow: taskRoot.windowContext; buttonFont: taskRoot.buttonFont; text: "Restablecer filtros"; subtle: true; visible: taskRoot.groupIndex !== 0 || taskRoot.statusIndex !== 0 || taskRoot.dateIndex !== 0; onClicked: taskRoot.resetFilters() }
        }
    }
    Widgets.Empty { themeWindow: taskRoot.windowContext;
        objectName: "taskEmptyState"
        visible: taskRoot.visibleCount === 0
        label: !taskRoot.categoryItems.length ? (taskRoot.exams ? "Todavía no hay exámenes. Aparecerán cuando se detecten en los resúmenes de tus clases." : "Todavía no hay tareas ni avisos. Aparecerán cuando generes resúmenes de tus clases.") :
            taskRoot.groupIndex !== 0 || taskRoot.dateIndex !== 0 ? "No hay resultados con estos filtros." :
            taskRoot.statusIndex === 1 ? (taskRoot.exams ? "No hay exámenes completados." : "No hay tareas completadas.") :
            taskRoot.exams ? "No hay exámenes pendientes." : "No hay tareas pendientes."
    }
    Repeater {
        objectName: "taskSubjectGroups"
        model: taskRoot.visibleGroups
        Widgets.Card { themeWindow: taskRoot.windowContext;
            id: taskGroupCard
            required property var modelData
            objectName: "taskGroup-" + modelData.key
            Layout.fillWidth: true; Layout.minimumWidth: 0
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Rectangle {
                    width: 36; height: 36; radius: 10
                    color: taskRoot.windowContext.blend(taskRoot.windowContext.surface, Qt.color(taskGroupCard.modelData.color), .18)
                    Shared.JIcon { themeWindow: taskRoot.windowContext; anchors.centerIn: parent; width: 20; height: 20; symbol: "book"; tint: taskRoot.windowContext.darkTheme ? taskRoot.windowContext.blend(Qt.color(taskGroupCard.modelData.color),Qt.color("#FFFFFF"),.48) : Qt.darker(taskGroupCard.modelData.color,1.35) }
                }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 3
                    Shared.Body { themeWindow: taskRoot.windowContext; Layout.fillWidth: true; font.weight: Font.DemiBold; text: taskGroupCard.modelData.name }
                    Shared.Small { themeWindow: taskRoot.windowContext; Layout.fillWidth: true; text: taskRoot.windowContext.countLabel(taskGroupCard.modelData.items.length, taskRoot.exams ? "examen" : "elemento", taskRoot.exams ? "exámenes" : "elementos") }
                }
            }
            Widgets.Separator { themeWindow: taskRoot.windowContext }
            Repeater {
                model: taskGroupCard.modelData.items
                ColumnLayout {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 10
                    Widgets.TaskRow { themeWindow: taskRoot.windowContext; buttonFont: taskRoot.buttonFont; pageBackend: taskRoot.pageBackend; item: modelData; showSubject: false; Layout.fillWidth: true; Layout.minimumWidth: 0 }
                    Widgets.Separator { themeWindow: taskRoot.windowContext; visible: index < taskGroupCard.modelData.items.length - 1 }
                }
            }
        }
    }
}
