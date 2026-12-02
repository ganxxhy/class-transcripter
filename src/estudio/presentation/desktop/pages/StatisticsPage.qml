import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../controls" as Shared
import "../widgets" as Widgets

ColumnLayout {
    id: statsRoot
    required property var windowContext
    required property var pageBackend
    required property string headingFont
    required property string buttonFont
    objectName: "statisticsPage"
    spacing: statsRoot.windowContext.cardSpacing
    readonly property var overview: statsRoot.windowContext.dash.statisticsOverview || ({buckets:[], subjects:[], totalSeconds:0})
    readonly property var ranges: [{value:"7d",label:"7 días"},{value:"28d",label:"4 semanas"},{value:"90d",label:"3 meses (90 días)"},{value:"all",label:"Todo"}]
    Widgets.PageTitle { themeWindow: statsRoot.windowContext; headingFont: statsRoot.headingFont; label: "Estadísticas"; description: "Actividad de tu archivo local. Consulta la duración transcrita y la distribución de tus clases." }
    Flow {
        Layout.fillWidth: true; spacing: 8
        Repeater {
            model: statsRoot.ranges
            Widgets.JButton { themeWindow: statsRoot.windowContext; buttonFont: statsRoot.buttonFont; required property var modelData; objectName: "statisticsRange-"+modelData.value; text: modelData.label; primary: statsRoot.windowContext.dash.statisticsRange===modelData.value; enabled: !statsRoot.pageBackend.busy; onClicked: statsRoot.pageBackend.setStatisticsRange(modelData.value) }
        }
    }
    GridLayout {
        Layout.fillWidth: true; columns: width>=900 ? 4 : 2; columnSpacing: statsRoot.windowContext.cardSpacing; rowSpacing: statsRoot.windowContext.cardSpacing
        Widgets.Card { themeWindow: statsRoot.windowContext; Layout.fillWidth: true; Layout.preferredWidth: 1; Shared.Small { themeWindow: statsRoot.windowContext; text: "Duración del periodo" } Shared.Head { themeWindow: statsRoot.windowContext; headingFont: statsRoot.headingFont; Layout.fillWidth: true; text: statsRoot.overview.totalSeconds ? statsRoot.overview.duration : "Sin actividad"; font.pixelSize: 24 } }
        Widgets.Card { themeWindow: statsRoot.windowContext; Layout.fillWidth: true; Layout.preferredWidth: 1; Shared.Small { themeWindow: statsRoot.windowContext; text: "Clases registradas" } Shared.Head { themeWindow: statsRoot.windowContext; headingFont: statsRoot.headingFont; Layout.fillWidth: true; text: statsRoot.overview.classCount ? String(statsRoot.overview.classCount) : "No hay clases"; font.pixelSize: 24 } }
        Widgets.Card { themeWindow: statsRoot.windowContext; Layout.fillWidth: true; Layout.preferredWidth: 1; Shared.Small { themeWindow: statsRoot.windowContext; text: "Días con transcripción" } Shared.Head { themeWindow: statsRoot.windowContext; headingFont: statsRoot.headingFont; Layout.fillWidth: true; text: statsRoot.overview.activeDays ? String(statsRoot.overview.activeDays) : "Sin actividad"; font.pixelSize: 24 } }
        Widgets.Card { themeWindow: statsRoot.windowContext; Layout.fillWidth: true; Layout.preferredWidth: 1; Shared.Small { themeWindow: statsRoot.windowContext; text: "Resúmenes listos" } Shared.Head { themeWindow: statsRoot.windowContext; headingFont: statsRoot.headingFont; Layout.fillWidth: true; text: statsRoot.overview.readyCount ? String(statsRoot.overview.readyCount) : "No hay resúmenes"; font.pixelSize: 24 } }
    }
    Widgets.Card { themeWindow: statsRoot.windowContext;
        objectName: "activityStatistics"
        Layout.fillWidth: true
        Shared.Section { themeWindow: statsRoot.windowContext; symbol: "chart"; label: "Evolución de la actividad"; caption: statsRoot.overview.grain === "day" ? "Por día" : statsRoot.overview.grain === "week" ? "Por semana" : statsRoot.overview.grain === "year" ? "Por año" : "Por mes" }
        Shared.Small { themeWindow: statsRoot.windowContext; Layout.fillWidth: true; text: statsRoot.overview.start ? statsRoot.overview.start.split("-").reverse().join("/")+" – "+statsRoot.overview.end.split("-").reverse().join("/") : "" }
        Widgets.Empty { themeWindow: statsRoot.windowContext; visible: !statsRoot.overview.totalSeconds; label: "No hay duración transcrita en este periodo." }
        Item {
            id: dailyPlot
            objectName: "dailyStatisticsPlot"
            visible: statsRoot.overview.totalSeconds > 0
            Layout.fillWidth: true; Layout.maximumWidth: 1050; Layout.alignment: Qt.AlignHCenter; Layout.preferredHeight: Math.max(175, Math.min(290, width/3.5))
            property var days: statsRoot.overview.buckets || []
            readonly property int bucketCount: days.length
            readonly property real maximumHours: {
                var peak = 2
                for (var i=0; i<days.length; ++i) peak = Math.max(peak, Math.ceil(days[i].seconds/3600))
                return peak + peak%2
            }
            property int selectedDay: Math.max(0, days.length-1)
            readonly property real leftEdge: 12
            readonly property real rightEdge: Math.max(leftEdge+1,width-46)
            readonly property real topEdge: 12
            readonly property real bottomEdge: height-32
            function px(i) { return leftEdge + (rightEdge-leftEdge)*(i+.5)/Math.max(1,days.length) }
            function py(seconds) { return bottomEdge-(bottomEdge-topEdge)*seconds/(maximumHours*3600) }
            function selectAt(x) { selectedDay = Math.max(0,Math.min(days.length-1,Math.floor((x-leftEdge)/(rightEdge-leftEdge)*days.length))) }
            onDaysChanged: { selectedDay = Math.max(0, days.length-1); if (dailyCanvas) dailyCanvas.requestPaint() }
            onSelectedDayChanged: if (dailyCanvas) dailyCanvas.requestPaint()
            activeFocusOnTab: visible
            Accessible.role: Accessible.Graphic
            Accessible.name: "Duración transcrita. Usa las flechas para consultar cada intervalo."
            Accessible.description: days.length && selectedDay < days.length ? days[selectedDay].detail + ": " + days[selectedDay].duration : "Sin datos"
            Keys.onLeftPressed: selectedDay = Math.max(0,selectedDay-1)
            Keys.onRightPressed: selectedDay = Math.max(0,Math.min(days.length-1,selectedDay+1))
            Canvas {
                id: dailyCanvas
                anchors.fill: parent
                renderTarget: Canvas.Image
                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
                onVisibleChanged: if (visible) requestPaint()
                Connections { target: statsRoot.windowContext; function onThemeChanged() { dailyCanvas.requestPaint() } }
                onPaint: {
                    var c=getContext("2d"); c.clearRect(0,0,width,height)
                    var d=dailyPlot; var days=d.days
                    if (days.length<1 || width<80 || height<80) return
                    c.strokeStyle=statsRoot.windowContext.line; c.lineWidth=1
                    for (var i=0;i<3;i++) {
                        var y=d.py(i*d.maximumHours*1800)
                        c.beginPath(); c.moveTo(d.leftEdge,y); c.lineTo(d.rightEdge,y); c.stroke()
                    }
                    // No smoothing between observations: the line preserves measured values.
                    c.beginPath(); c.moveTo(d.px(0),d.bottomEdge)
                    for (var j=0;j<days.length;j++) c.lineTo(d.px(j),d.py(days[j].seconds))
                    c.lineTo(d.px(days.length-1),d.bottomEdge); c.closePath()
                    var area=c.createLinearGradient(0,d.topEdge,0,d.bottomEdge)
                    area.addColorStop(0,Qt.rgba(statsRoot.windowContext.accent.r,statsRoot.windowContext.accent.g,statsRoot.windowContext.accent.b,.28))
                    area.addColorStop(1,Qt.rgba(statsRoot.windowContext.accent.r,statsRoot.windowContext.accent.g,statsRoot.windowContext.accent.b,.025))
                    c.fillStyle=area; c.fill()
                    c.beginPath(); c.moveTo(d.px(0),d.py(days[0].seconds))
                    for (var k=1;k<days.length;k++) c.lineTo(d.px(k),d.py(days[k].seconds))
                    c.strokeStyle=statsRoot.windowContext.accent; c.lineWidth=2.5; c.lineJoin="round"; c.lineCap="round"; c.stroke()
                    if (days.length<=16) {
                        for (var m=0;m<days.length;m++) {
                            c.beginPath(); c.arc(d.px(m),d.py(days[m].seconds),2.5,0,Math.PI*2); c.fillStyle=statsRoot.windowContext.accent; c.fill()
                        }
                    }
                    var selected=d.selectedDay; var x=d.px(selected); var sy=d.py(days[selected].seconds)
                    c.beginPath(); c.moveTo(x,d.topEdge); c.lineTo(x,d.bottomEdge); c.strokeStyle=statsRoot.windowContext.line; c.lineWidth=1; c.stroke()
                    c.beginPath(); c.arc(x,sy,4,0,Math.PI*2); c.fillStyle=statsRoot.windowContext.accent; c.fill()
                }
            }
            Repeater {
                model: 3
                Shared.Small { themeWindow: statsRoot.windowContext;
                    required property int index
                    text: String(index*dailyPlot.maximumHours/2)+" h"
                    x: dailyPlot.rightEdge+8; y: dailyPlot.py(index*dailyPlot.maximumHours*1800)-height/2
                }
            }
            Repeater {
                model: { var n=dailyPlot.days.length; var count=Math.min(n,Math.max(2,Math.floor(dailyPlot.width/90))); var result=[]; for(var i=0;i<count;i++) result.push(Math.round(i*(n-1)/Math.max(1,count-1))); return result }
                Shared.Small { themeWindow: statsRoot.windowContext;
                    required property int modelData
                    text: dailyPlot.days.length > modelData ? dailyPlot.days[modelData].label : ""
                    x: Math.max(0,Math.min(dailyPlot.rightEdge-width/2,dailyPlot.px(modelData)-width/2)); y: dailyPlot.bottomEdge+10
                }
            }
            MouseArea { anchors.fill: parent; acceptedButtons: Qt.LeftButton; hoverEnabled: true; onPositionChanged: mouse => dailyPlot.selectAt(mouse.x); onPressed: mouse => { dailyPlot.forceActiveFocus(); dailyPlot.selectAt(mouse.x) } }
            Rectangle { anchors.fill: parent; color: "transparent"; radius: 8; border.width: dailyPlot.activeFocus ? 1 : 0; border.color: statsRoot.windowContext.blue }
        }
        Shared.Body { themeWindow: statsRoot.windowContext; objectName: "dailyStatisticsSelection"; visible: dailyPlot.visible; text: dailyPlot.days.length && dailyPlot.selectedDay < dailyPlot.days.length ? dailyPlot.days[dailyPlot.selectedDay].detail + " · " + dailyPlot.days[dailyPlot.selectedDay].duration + " · " + statsRoot.windowContext.countLabel(dailyPlot.days[dailyPlot.selectedDay].classes,"clase","clases") : ""; color: statsRoot.windowContext.mute; Layout.alignment: Qt.AlignHCenter }
        Shared.Small { themeWindow: statsRoot.windowContext; Layout.fillWidth: true; visible: dailyPlot.visible && statsRoot.overview.previousDuration !== ""; text: "Periodo anterior de igual duración: "+statsRoot.overview.previousDuration+(statsRoot.overview.previousPercent !== null ? " · "+(statsRoot.overview.previousPercent>0?"+":"")+statsRoot.overview.previousPercent+" %" : "") }
    }
    GridLayout {
        Layout.fillWidth: true; columns: width>=800 ? 2 : 1; columnSpacing: statsRoot.windowContext.cardSpacing; rowSpacing: statsRoot.windowContext.cardSpacing
        Widgets.Card { themeWindow: statsRoot.windowContext;
            objectName: "statsCalendarCard"
            Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
            Shared.Section { themeWindow: statsRoot.windowContext; symbol: "calendar"; label: "Esta semana y este mes" }
            RowLayout { Layout.fillWidth: true; Shared.Body { themeWindow: statsRoot.windowContext; text: "Semana actual"; Layout.fillWidth: true } Shared.Head { themeWindow: statsRoot.windowContext; headingFont: statsRoot.headingFont; text: statsRoot.overview.weekDuration || ""; font.pixelSize: 19 } }
            RowLayout { Layout.fillWidth: true; Shared.Body { themeWindow: statsRoot.windowContext; text: "Mes actual"; Layout.fillWidth: true } Shared.Head { themeWindow: statsRoot.windowContext; headingFont: statsRoot.headingFont; text: statsRoot.overview.monthDuration || ""; font.pixelSize: 19 } }
            Widgets.Separator { themeWindow: statsRoot.windowContext }
            RowLayout { Layout.fillWidth: true; Shared.Body { themeWindow: statsRoot.windowContext; text: "Horario semanal actual"; Layout.fillWidth: true } Shared.Body { themeWindow: statsRoot.windowContext; text: statsRoot.windowContext.dash.plannedWeekSeconds ? statsRoot.windowContext.dash.plannedWeekDuration : "Sin horario" } }
            Shared.Small { themeWindow: statsRoot.windowContext; Layout.fillWidth: true; text: "Referencia del horario configurado, no asistencia histórica. La semana en curso puede estar incompleta." }
        }
        Widgets.Card { themeWindow: statsRoot.windowContext;
            objectName: "statsInsightsCard"
            Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
            Shared.Section { themeWindow: statsRoot.windowContext; symbol: "list"; label: "Lo que dicen tus datos" }
            Shared.Body { themeWindow: statsRoot.windowContext; Layout.fillWidth: true; visible: !!statsRoot.overview.bestDay; text: "Día más activo: "+statsRoot.overview.bestDay+" · "+statsRoot.overview.bestDuration }
            Shared.Body { themeWindow: statsRoot.windowContext; Layout.fillWidth: true; visible: !!statsRoot.overview.average; text: "Media por día activo: "+statsRoot.overview.average }
            Shared.Body { themeWindow: statsRoot.windowContext; Layout.fillWidth: true; visible: !statsRoot.overview.activeDays; text: "Todavía no hay actividad transcrita en el periodo." }
            Shared.Body { themeWindow: statsRoot.windowContext; Layout.fillWidth: true; text: statsRoot.windowContext.dash.pending.length ? statsRoot.windowContext.countLabel(statsRoot.windowContext.dash.pending.length,"tarea o examen pendiente","tareas o exámenes pendientes")+" en total." : "No hay tareas ni exámenes pendientes." }
            Shared.Body { themeWindow: statsRoot.windowContext; Layout.fillWidth: true; text: statsRoot.windowContext.dash.withoutSummaryCount ? statsRoot.windowContext.countLabel(statsRoot.windowContext.dash.withoutSummaryCount,"clase finalizada sin resumen","clases finalizadas sin resumen")+" en total." : "No hay clases finalizadas pendientes de resumen." }
        }
    }
    Widgets.Card { themeWindow: statsRoot.windowContext;
        objectName: "subjectStatistics"
        Layout.fillWidth: true
        Shared.Section { themeWindow: statsRoot.windowContext; symbol: "book"; label: "Distribución por asignatura"; caption: "Periodo seleccionado" }
        Widgets.Empty { themeWindow: statsRoot.windowContext; visible: !statsRoot.overview.subjects.length; label: "No hay clases en este periodo." }
        Repeater {
            objectName: "subjectStatisticsRows"
            model: statsRoot.overview.subjects
            ColumnLayout {
                required property var modelData
                Layout.fillWidth: true; spacing: 6
                RowLayout {
                    Layout.fillWidth: true
                    Rectangle { width: 9; height: 9; radius: 4.5; color: modelData.color }
                    Shared.Body { themeWindow: statsRoot.windowContext; text: modelData.name; Layout.fillWidth: true }
                    Shared.Small { themeWindow: statsRoot.windowContext; text: modelData.duration+" · "+Math.round(modelData.percent)+" % · "+statsRoot.windowContext.countLabel(modelData.classes,"clase","clases") }
                }
                Rectangle {
                    Layout.fillWidth: true; implicitHeight: 7; radius: 3.5; color: statsRoot.windowContext.paper
                    Rectangle { width: parent.width * modelData.percent/100; height: parent.height; radius: 3.5; color: modelData.color }
                }
            }
        }
        Shared.Small { themeWindow: statsRoot.windowContext; Layout.fillWidth: true; visible: statsRoot.overview.missingDateCount > 0; text: statsRoot.windowContext.countLabel(statsRoot.overview.missingDateCount,"clase fuera del intervalo de fechas válido","clases fuera del intervalo de fechas válido")+"; no se incluyen en las estadísticas." }
    }
}
