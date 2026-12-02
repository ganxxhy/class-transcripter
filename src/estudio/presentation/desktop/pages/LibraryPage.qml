import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../controls" as Shared
import "../widgets" as Widgets

ColumnLayout {
    id: library
    required property var windowContext
    required property var pageBackend
    required property string headingFont
    required property string buttonFont
    required property string clockFont
    spacing: library.windowContext.cardSpacing
    objectName: "classLibrary"
    readonly property bool detailLoading: !!library.pageBackend.requestedClassId && library.pageBackend.requestedClassId !== (library.windowContext.detail.id || "")
    property bool showingDetail: detailLoading || !!library.windowContext.detail.id
    readonly property bool summariesOnly: library.windowContext.page === "Resúmenes"
    readonly property var selectedSubject: library.windowContext.dash.subjects.find(function(s){return s.id===library.windowContext.subjectFilter}) || ({})
    readonly property bool subjectOpen: !summariesOnly && !!selectedSubject.id
    readonly property bool overview: !showingDetail && !summariesOnly && !subjectOpen
    readonly property var matchingClasses: library.windowContext.filteredClasses(summariesOnly)
    readonly property var subjectSlots: subjectOpen ? library.windowContext.dash.schedule.filter(function(h){return h.subjectId===selectedSubject.id}) : []
    readonly property var subjectPending: subjectOpen ? library.windowContext.dash.pending.filter(function(t){return t.subjectId===selectedSubject.id}) : []
    readonly property bool limitedHistory: overview && !library.windowContext.libraryAllHistory && !library.windowContext.query.trim()
    function selectSubject(id) {
        library.windowContext.selectLibrarySubject(id)
    }
    Widgets.PageTitle { themeWindow: library.windowContext; headingFont: library.headingFont; backVisible: library.showingDetail || library.subjectOpen || (library.overview && library.windowContext.libraryAllHistory)
        backLabel: library.showingDetail ? library.windowContext.classBackLabel() : "Volver a asignaturas"
        onBackRequested: {
            if (library.showingDetail) library.windowContext.backFromClass()
            else library.selectSubject("")
        }
        label: showingDetail ? (detailLoading ? (summariesOnly ? "Resumen" : "Clase") : (library.windowContext.detail.title || "Clase")) : subjectOpen ? selectedSubject.name : summariesOnly ? "Resúmenes" : "Mis clases"
        description: showingDetail ? (detailLoading ? "Cargando los contenidos de la clase…" : (library.windowContext.detail.subject || "")+" · "+(library.windowContext.detail.date || "")) : subjectOpen ? "Clases grabadas, horario y pendientes de esta asignatura." : summariesOnly ? "Consulta y genera tus apuntes." : "Entra en una asignatura para consultar sus clases y apuntes."
    }
    RowLayout {
        visible: library.overview; Layout.fillWidth: true
        Shared.Section { themeWindow: library.windowContext; symbol: "book"; label: "Mis asignaturas"; caption: library.windowContext.dash.subjects.length ? String(library.windowContext.dash.subjects.length) : ""; Layout.fillWidth: true }
        Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: "Añadir asignatura"; symbol: "book"; enabled: library.windowContext.canEdit; onClicked: library.windowContext.subjectDialogFor(null) }
    }
    Widgets.Empty { themeWindow: library.windowContext; visible: library.overview && !library.windowContext.dash.subjects.length; label: "Todavía no tienes asignaturas. Añade una para organizar tus clases." }
    GridLayout {
        id: subjectGrid
        objectName: "subjectGrid"
        visible: library.overview && library.windowContext.dash.subjects.length>0
        Layout.fillWidth: true
        columns: Math.max(1, Math.min(3, Math.floor((width+library.windowContext.cardSpacing)/(285+library.windowContext.cardSpacing))))
        rowSpacing: library.windowContext.cardSpacing; columnSpacing: library.windowContext.cardSpacing
        Repeater {
            objectName: "subjectCards"
            model: library.windowContext.dash.subjects
            Widgets.Card { themeWindow: library.windowContext; id: subjectCard
                required property var modelData
                objectName: "subjectCard-"+modelData.id
                readonly property color subjectTint: modelData.color
                Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.preferredWidth: 1
                Layout.fillHeight: true
                inset: 16
                color: subjectHover.hovered ? library.windowContext.blend(library.windowContext.surface,subjectTint,.09) : Qt.rgba(library.windowContext.surface.r,library.windowContext.surface.g,library.windowContext.surface.b,library.windowContext.effectiveCardOpacity)
                HoverHandler { id: subjectHover; cursorShape: Qt.PointingHandCursor }
                TapHandler { acceptedButtons: Qt.LeftButton; onTapped: if (!subjectMenuButton.hovered) library.selectSubject(subjectCard.modelData.id) }
                TapHandler { acceptedButtons: Qt.RightButton; onTapped: subjectActions.popup() }
                Widgets.JMenu { themeWindow: library.windowContext; id: subjectActions
                    Widgets.JMenuItem { themeWindow: library.windowContext; text: "Abrir asignatura"; onTriggered: library.selectSubject(subjectCard.modelData.id) }
                    Widgets.JMenuItem { themeWindow: library.windowContext; text: library.windowContext.rec.active ? "Cambiar a esta asignatura" : "Grabar esta asignatura"; enabled: !library.pageBackend.busy && (library.windowContext.rec.active || library.windowContext.canStart); onTriggered: library.windowContext.startForSubject(subjectCard.modelData.id) }
                    Widgets.JMenuItem { themeWindow: library.windowContext; text: "Editar asignatura"; enabled: library.windowContext.canEdit; onTriggered: library.windowContext.subjectDialogFor(subjectCard.modelData) }
                    Widgets.JMenuItem { themeWindow: library.windowContext; text: "Eliminar asignatura"; enabled: library.windowContext.canEdit; onTriggered: {library.windowContext.requestDeletion("subject", subjectCard.modelData.id, -1)} }
                }
                RowLayout {
                    Layout.fillWidth: true; spacing: 10
                    Rectangle {
                        Layout.preferredWidth: 42; Layout.preferredHeight: 42; radius: 12
                        color: library.windowContext.blend(library.windowContext.surface,subjectCard.subjectTint,.18)
                        Shared.JIcon { themeWindow: library.windowContext; anchors.centerIn: parent; symbol: "book"; tint: subjectCard.modelData.color }
                    }
                    Shared.Body { themeWindow: library.windowContext; text: subjectCard.modelData.name; font.weight: Font.Bold; Layout.fillWidth: true; Layout.minimumWidth: 0; maximumLineCount: 2; elide: Text.ElideRight }
                    Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; id: subjectMenuButton; text: "⋯"; subtle: true; Layout.preferredWidth: 32; padding: 3; Accessible.name: "Acciones de "+subjectCard.modelData.name; onClicked: subjectActions.popup() }
                }
                Shared.Small { themeWindow: library.windowContext; objectName: "subjectAudio-"+subjectCard.modelData.id; text: library.windowContext.subjectAudioLabel(subjectCard.modelData); Layout.fillWidth: true }
                Shared.Small { themeWindow: library.windowContext; objectName: "subjectSummaries-"+subjectCard.modelData.id; text: library.windowContext.countLabel(subjectCard.modelData.readyCount, "resumen disponible", "resúmenes disponibles"); Layout.fillWidth: true }
                Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: library.windowContext.line; opacity: .45 }
                Shared.Small { themeWindow: library.windowContext; text: "Próxima clase"; Layout.fillWidth: true }
                Shared.Body { themeWindow: library.windowContext; text: subjectCard.modelData.nextClass && subjectCard.modelData.nextClass.start ? subjectCard.modelData.nextClass.dayText+" · "+subjectCard.modelData.nextClass.start : "Sin horario próximo"; Layout.fillWidth: true; font.weight: Font.DemiBold }
                Shared.Small { themeWindow: library.windowContext; objectName: "subjectPending-"+subjectCard.modelData.id; text: library.windowContext.subjectPendingLabel(subjectCard.modelData); Layout.fillWidth: true }
                Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: "Ver asignatura"; symbol: "arrow"; subtle: true; Layout.fillWidth: true; onClicked: library.selectSubject(subjectCard.modelData.id) }
            }
        }
    }
    Widgets.Card { themeWindow: library.windowContext; visible: !library.showingDetail && library.subjectOpen; Layout.fillWidth: true
        Flow {
            Layout.fillWidth: true; spacing: 8
            Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: library.windowContext.rec.active ? "Cambiar asignatura" : "Grabar clase"; primary: true; enabled: !library.pageBackend.busy && (library.windowContext.rec.active || library.windowContext.canStart); onClicked: library.windowContext.startForSubject(library.selectedSubject.id) }
            Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: "Editar asignatura"; enabled: library.windowContext.canEdit; onClicked: library.windowContext.subjectDialogFor(library.selectedSubject) }
            Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: "Eliminar asignatura"; danger: true; enabled: library.windowContext.canEdit; onClicked: {library.windowContext.requestDeletion("subject", library.selectedSubject.id, -1)} }
        }
        Shared.Body { themeWindow: library.windowContext; text: library.windowContext.subjectAudioLabel(library.selectedSubject)+" · "+library.windowContext.countLabel(library.selectedSubject.readyCount, "resumen disponible", "resúmenes disponibles"); Layout.fillWidth: true }
    }
    Widgets.Card { themeWindow: library.windowContext; objectName: "summarySubjectFilter"
        visible: !library.showingDetail && library.summariesOnly; Layout.fillWidth: true
        Shared.Section { themeWindow: library.windowContext; symbol: "book"; label: "Filtrar por asignatura"; Layout.fillWidth: true }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: "Todas"; primary: library.windowContext.subjectFilter === ""; onClicked: library.windowContext.subjectFilter="" }
            Repeater { model: library.windowContext.dash.subjects; Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; required property var modelData; text: modelData.name; primary: library.windowContext.subjectFilter===modelData.id; onClicked: library.windowContext.subjectFilter=modelData.id } }
        }
    }
    Widgets.Card { themeWindow: library.windowContext; visible: !library.showingDetail; Layout.fillWidth: true
        RowLayout {
            Layout.fillWidth: true
            Shared.Section { themeWindow: library.windowContext; symbol: "doc"; label: library.summariesOnly ? "Resúmenes y generación" : library.subjectOpen ? "Clases grabadas" : library.limitedHistory ? "Últimas clases grabadas" : "Historial de clases"; caption: library.matchingClasses.length ? String(library.matchingClasses.length) : ""; Layout.fillWidth: true }
            Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; visible: library.overview && library.matchingClasses.length>10 && !library.windowContext.query.trim(); text: library.windowContext.libraryAllHistory ? "Ver recientes" : "Ver todas"; subtle: true; onClicked: library.windowContext.libraryAllHistory=!library.windowContext.libraryAllHistory }
        }
        Widgets.AutoSummaryControl { themeWindow: library.windowContext; pageBackend: library.pageBackend }
        Shared.JField { themeWindow: library.windowContext; Layout.fillWidth: true; placeholderText: "Filtrar por título, asignatura o fecha"; text: library.windowContext.query; onTextEdited: {library.windowContext.setLibraryQuery(text)} }
        Widgets.Empty { themeWindow: library.windowContext; visible: library.matchingClasses.length===0; label: "No hay clases que coincidan con esta selección." }
        Repeater { objectName: "libraryClassRows"; model: library.limitedHistory ? library.matchingClasses.slice(0,10) : library.matchingClasses; Widgets.ClassRow { themeWindow: library.windowContext; pageBackend: library.pageBackend; buttonFont: library.buttonFont; required property var modelData; item: modelData; Layout.fillWidth: true } }
    }
    Widgets.Card { themeWindow: library.windowContext; visible: !library.showingDetail && library.subjectOpen; Layout.fillWidth: true
        RowLayout { Layout.fillWidth: true; Shared.Section { themeWindow: library.windowContext; symbol: "calendar"; label: "Horario habitual"; Layout.fillWidth: true } Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: "Ver horario"; subtle: true; onClicked: library.windowContext.openContextPage("Horario") } }
        Widgets.Empty { themeWindow: library.windowContext; visible: !library.subjectSlots.length; label: "Esta asignatura no tiene franjas en el horario." }
        Repeater { model: library.subjectSlots; RowLayout { required property var modelData; Layout.fillWidth: true; Shared.Body { themeWindow: library.windowContext; text: modelData.dayLabel; Layout.fillWidth: true } Shared.Small { themeWindow: library.windowContext; text: modelData.start+"–"+modelData.end+(modelData.room ? " · "+modelData.room : ""); Layout.fillWidth: true } } }
    }
    Widgets.Card { themeWindow: library.windowContext; visible: !library.showingDetail && library.subjectOpen; Layout.fillWidth: true
        Shared.Section { themeWindow: library.windowContext; symbol: "list"; label: "Pendientes de la asignatura"; caption: library.subjectPending.length ? String(library.subjectPending.length) : "" }
        Widgets.Empty { themeWindow: library.windowContext; visible: !library.subjectPending.length; label: "No tienes tareas ni exámenes pendientes de esta asignatura." }
        Repeater { model: library.subjectPending; Widgets.TaskRow { themeWindow: library.windowContext; pageBackend: library.pageBackend; buttonFont: library.buttonFont; required property var modelData; item: modelData; Layout.fillWidth: true } }
    }
    Widgets.Card { themeWindow: library.windowContext; objectName: "detailLoadingCard"
        visible: library.detailLoading; Layout.fillWidth: true
        Shared.SkeletonBlock { themeWindow: library.windowContext; objectName: "detailLoadingSkeleton"; lines: 6 }
        Shared.SkeletonBlock { themeWindow: library.windowContext; lines: 3 }
    }
    Widgets.Card { themeWindow: library.windowContext; id: classDetailCard
        visible: library.showingDetail && !library.detailLoading; Layout.fillWidth: true
        property bool summaryBusy: !!library.windowContext.detail.id && (!!library.windowContext.detail.summaryProcessing || (library.pageBackend.summarizing && library.pageBackend.summaryTarget === library.windowContext.detail.id))
        property bool transcriptBusy: !!library.windowContext.detail.id && (!!library.windowContext.detail.active || !!library.windowContext.detail.transcribing)
        property string visibleText: classTabs.currentIndex===0 ? (library.windowContext.detail.summary || "") : (library.windowContext.detail.transcript || "")
        property bool showSkeleton: classTabs.currentIndex===0 ? classDetailCard.summaryBusy : classDetailCard.transcriptBusy && !library.windowContext.detail.transcript
        property int segmentLimit: 80
        property string displayedId: library.windowContext.detail.id || ""
        onDisplayedIdChanged: { segmentLimit=80; if (classTabs) classTabs.currentIndex=0 }
        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            Widgets.Pill { themeWindow: library.windowContext; label: classDetailCard.summaryBusy ? (library.windowContext.detail.status === "En cola" ? "En cola" : "Resumiendo") : library.windowContext.classStatus(detail); tint: library.windowContext.statusTint(label) }
        }
        RowLayout {
            Layout.fillWidth: true
            Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; id: generateSummaryButton
                objectName: "generateSummaryButton"
                text: classDetailCard.summaryBusy ? "Generando…" : library.windowContext.detail.summary ? "Regenerar resumen" : "Generar resumen"
                primary: true
                enabled: library.showingDetail && !library.pageBackend.busy && !library.pageBackend.summarizing && !library.windowContext.detail.active && !library.windowContext.detail.processing && !classDetailCard.summaryBusy && !!library.windowContext.detail.transcript && !!library.windowContext.cfg.localSummaries
                onClicked: {
                    if (library.windowContext.detail.summary) library.windowContext.requestRegeneration()
                    else library.pageBackend.generateSummary(library.windowContext.detail.id)
                }
            }
            Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: "Mover"; enabled: library.showingDetail && !library.pageBackend.busy && !library.windowContext.detail.active && !library.windowContext.detail.processing && !classDetailCard.summaryBusy; onClicked: {library.windowContext.requestMoveClass(library.windowContext.detail.id, library.windowContext.detail.subjectId)} }
            Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: "Eliminar"; danger: true; subtle: true; enabled: library.showingDetail && !library.pageBackend.busy && !library.windowContext.detail.active && !library.windowContext.detail.processing && !classDetailCard.summaryBusy; onClicked: {library.windowContext.requestDeletion("class", library.windowContext.detail.id, -1)} }
            Item { Layout.fillWidth: true }
        }
        Shared.Small { themeWindow: library.windowContext; text: library.windowContext.dash.autoSummaries ? "Resúmenes automáticos activados" : "Resúmenes automáticos desactivados · Generación manual"; Layout.fillWidth: true }
        Shared.Body { themeWindow: library.windowContext; text: library.windowContext.detail.error || ""; color: library.windowContext.dangerColor; visible: !!library.windowContext.detail.error; Layout.fillWidth: true }
        RowLayout {
            visible: !!library.windowContext.detail.transcript && !library.windowContext.cfg.localSummaries && !classDetailCard.summaryBusy
            Layout.fillWidth: true
            Shared.Small { themeWindow: library.windowContext; text: "Configura un proveedor de IA para generar apuntes."; Layout.fillWidth: true }
            Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: "Configurar IA"; subtle: true; onClicked: library.windowContext.openSettings("ai") }
        }
        TabBar { id: classTabs; objectName: "classTabs"; Layout.fillWidth: true; padding: 4; spacing: 4; background: Rectangle { color: library.windowContext.paper; radius: 13 } Widgets.JTab { themeWindow: library.windowContext; text: "Resumen" } Widgets.JTab { themeWindow: library.windowContext; text: "Transcripción" } }
        RowLayout {
            Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: "Copiar"; subtle: true; enabled: !!classDetailCard.visibleText && !(classTabs.currentIndex===0 && classDetailCard.summaryBusy); onClicked: library.pageBackend.copyText(classDetailCard.visibleText) }
            Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: classTabs.currentIndex===0 ? "Guardar Markdown" : "Guardar TXT"; subtle: true; enabled: !!classDetailCard.visibleText && !(classTabs.currentIndex===0 && classDetailCard.summaryBusy); onClicked: library.pageBackend.exportText(classDetailCard.visibleText,classTabs.currentIndex===0?"md":"txt") }
            Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: "PDF"; subtle: true; enabled: !!classDetailCard.visibleText && !(classTabs.currentIndex===0 && classDetailCard.summaryBusy); onClicked: library.pageBackend.exportPdf(classDetailCard.visibleText,classTabs.currentIndex===0) }
        }
        Shared.Small { themeWindow: library.windowContext; visible: classDetailCard.transcriptBusy && classTabs.currentIndex===1; text: library.windowContext.detail.active ? "Capturando y transcribiendo. El texto se actualiza al procesar cada fragmento." : "Transcribiendo los últimos fragmentos…"; color: library.windowContext.warningColor; Layout.fillWidth: true }
        Shared.Small { themeWindow: library.windowContext; visible: classDetailCard.showSkeleton && classTabs.currentIndex===0; text: library.windowContext.detail.status==="En cola" ? "El resumen está en cola…" : "Generando los apuntes de la clase…"; color: library.windowContext.warningColor; Layout.fillWidth: true }
        Shared.SkeletonBlock { themeWindow: library.windowContext; objectName: "classSkeleton"; visible: classDetailCard.showSkeleton; lines: classTabs.currentIndex===0 ? 6 : 4 }
        Widgets.Empty { themeWindow: library.windowContext; visible: !classDetailCard.showSkeleton && !classDetailCard.visibleText; label: classTabs.currentIndex===0 ? (classDetailCard.transcriptBusy ? "El resumen estará disponible después de la transcripción." : "Esta clase aún no tiene resumen.") : "No hay texto transcrito." }
        Repeater {
            model: classTabs.currentIndex===1 && library.showingDetail ? (library.windowContext.detail.segments || []).slice(0,classDetailCard.segmentLimit) : []
            Rectangle {
                required property var modelData
                Layout.fillWidth: true; radius: 13; color: library.windowContext.paper
                implicitHeight: segmentColumn.implicitHeight+24
                ColumnLayout {
                    id: segmentColumn; anchors.fill: parent; anchors.margins: 12; spacing: 4
                    Shared.Small { themeWindow: library.windowContext; text: modelData.time; font.family: library.clockFont; color: library.windowContext.mute; Layout.fillWidth: true }
                    TextArea { objectName: "segmentText"; Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.preferredWidth: 1; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText; text: modelData.text; color: library.windowContext.ink; font.pixelSize: 15; padding: 0; background: null; selectionColor: library.windowContext.selectedColor; selectedTextColor: library.windowContext.ink }
                }
            }
        }
        Widgets.JButton { themeWindow: library.windowContext; buttonFont: library.buttonFont; text: "Mostrar más fragmentos"; visible: classTabs.currentIndex===1 && (library.windowContext.detail.segments||[]).length>classDetailCard.segmentLimit; Layout.alignment: Qt.AlignHCenter; onClicked: classDetailCard.segmentLimit+=80 }
    }
    GridLayout {
        id: summaryGrid
        objectName: "summaryGrid"
        visible: library.showingDetail && !library.detailLoading && classTabs.currentIndex===0 && !classDetailCard.summaryBusy && !!library.windowContext.detail.summary
        Layout.fillWidth: true; Layout.minimumWidth: 0
        columns: width >= 900 ? 2 : 1
        rowSpacing: library.windowContext.cardSpacing; columnSpacing: library.windowContext.cardSpacing
        Repeater {
            model: summaryGrid.visible ? (library.windowContext.detail.summarySections || []) : []
            Widgets.Card { themeWindow: library.windowContext; id: summarySectionCard
                required property var modelData
                objectName: "summaryCard-"+modelData.key
                Layout.columnSpan: modelData.key === "summary" ? summaryGrid.columns : 1
                Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.preferredWidth: 1
                Layout.alignment: Qt.AlignTop
                Shared.Section { themeWindow: library.windowContext; symbol: summarySectionCard.modelData.icon; label: summarySectionCard.modelData.label; Layout.fillWidth: true }
                TextArea {
                    objectName: "summaryText-"+summarySectionCard.modelData.key
                    Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.preferredWidth: 1
                    Layout.preferredHeight: contentHeight + topPadding + bottomPadding
                    readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap
                    textFormat: TextEdit.RichText
                    text: summarySectionCard.modelData.html.replace(/color:#0D2340/g,"color:"+String(library.windowContext.ink)).replace(/color:#2563EB/g,"color:"+String(library.windowContext.blue))
                    color: library.windowContext.ink; font.family: library.buttonFont; font.pixelSize: 15; padding: 0
                    selectionColor: library.windowContext.selectedColor; selectedTextColor: library.windowContext.ink
                    background: null
                }
            }
        }
    }
}
