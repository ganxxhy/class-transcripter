import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Effects
import "controls" as Shared
import "widgets" as Widgets
import "pages" as Pages

ApplicationWindow {
    id: win
    property int modalDepth: 0
    readonly property bool modalBlur: modalDepth > 0
    visible: true
    width: 1240
    height: 790
    minimumWidth: 980
    minimumHeight: 680
    title: "Estudio · Jornada"
    color: win.sidebar
    font.family: uiFont
    font.pixelSize: 14
    property var theme: backend.appearance
    property bool darkTheme: !!theme.dark
    property color ink: theme.ink
    property color mute: theme.muted
    property color surface: theme.surface
    property color paper: theme.paper
    property color sidebar: theme.sidebar
    property color line: theme.line
    property color inputBorder: theme.border
    property color hoverColor: theme.controlHover
    readonly property color secondaryColor: theme.secondary
    readonly property color secondaryHover: theme.secondaryHover
    readonly property color secondaryPressed: theme.secondaryPressed
    readonly property color controlInk: theme.controlAccentInk
    readonly property color disclosureColor: theme.disclosure
    readonly property color controlColor: theme.control
    readonly property color pressedColor: theme.controlPressed
    property color disabledColor: theme.disabled
    property color blue: cardPreview && effectiveCardOpacity < (theme.cardOpacity || 87)/100 ? win.ink : theme.accentInk
    property color accent: theme.accent
    property color accentForeground: theme["onAccent"]
    property color accentHover: theme.accentHover
    property color accentPressed: theme.accentPressed
    readonly property color scrollAccent: theme.scrollAccent
    property color dangerColor: theme.danger
    property color sun: "#FF7A2F"
    property color teal: theme.teal
    palette.window: win.sidebar
    palette.windowText: win.ink
    palette.base: win.surface
    palette.text: win.ink
    palette.button: win.secondaryColor
    palette.buttonText: win.ink
    palette.highlight: win.accent
    palette.highlightedText: win.accentForeground
    palette.mid: win.line
    palette.dark: win.inputBorder
    palette.placeholderText: win.mute
    function blend(a,b,t) { return Qt.rgba(a.r+(b.r-a.r)*t,a.g+(b.g-a.g)*t,a.b+(b.b-a.b)*t,1) }
    property color selectedColor: theme.selected
    property color recordColor: darkTheme ? "#FF9195" : "#B42334"
    property color recordBg: blend(surface,recordColor,.12)
    property bool activelyRecording: !!rec.recording
    property bool waitingSchedule: !!rec.active && !rec.recording && rec.mode === "auto"
    readonly property var modelPreparation: rec.modelPreparation || ({})
    readonly property string preparationLabel: modelPreparation.phase === "downloading" ? "Descargando modelo" : modelPreparation.phase === "checking" ? "Comprobando modelo" : "Cargando modelo"
    property string recordingLabel: rec.status === "Error de inicio" ? "Error de inicio" : activelyRecording ? "Grabando" : waitingSchedule ? "Automático en espera" : rec.active ? "Iniciando captura" : rec.draining ? "Transcribiendo" : rec.loading ? preparationLabel : !rec.modelReady ? "Modelo no disponible" : "En espera"
    property string recordingDetail: activelyRecording ? (rec.subject || "Clase activa")+" · "+clock(rec.seconds) : waitingSchedule ? "Se iniciará al llegar una clase" : rec.draining ? "Procesando audio pendiente" : rec.loading ? "Cargando Whisper" : !rec.modelReady ? "Revisa el registro o reintenta" : "Micrófono inactivo"
    readonly property var cardPreview: win.page === "Ajustes" && pageLoader.item ? pageLoader.item.cardPreview : null
    readonly property int cardSpacing: cardPreview ? cardPreview.previewSpacing : (dash.appearance.cardSpacing || 20)
    readonly property real effectiveCardOpacity: cardPreview ? cardPreview.previewOpacity : (win.theme.cardOpacity || 87)/100
    property var dash: backend.model
    property var rec: backend.state
    property var cfg: backend.settings
    property var detail: backend.detail
    property string page: "Inicio"
    property string query: ""
    property string subjectFilter: ""
    property bool libraryAllHistory: false
    property var detailOrigin: null
    property var contextOrigin: null
    property bool liveScrollHovered: false
    property bool night: !!dash.sky.dark
    property color skyTop: dash.sky.top
    property color skyMiddle: dash.sky.middle
    property color skyBottom: dash.sky.bottom
    property color skyText: dash.sky.ink
    property color skyMuted: dash.sky.muted
    onPageChanged: {
        if (backend) backend.audioVisible(page === "Grabaciones")
        if (scroll) { scroll.cancelFlick(); scroll.contentY = 0 }
    }
    property bool canStart: !backend.busy && !rec.active && !rec.draining && !rec.loading && !!rec.modelReady
    property bool summaryRunning: backend.summarizing || dash.classes.some(function(c){return c.summaryProcessing})
    property bool transcriptRunning: !!rec.recording || (!!rec.draining && !rec.active) || dash.classes.some(function(c){return c.transcribing})
    // A worker can transcribe a previous class while automatic capture is idle.
    // Do not mistake the lifetime of the transcription thread for actual work.
    readonly property bool pendingTranscription: (!!rec.draining && !rec.active) || dash.classes.some(function(c){return c.transcribing})
    readonly property string summaryClassId: backend.summaryTarget || firstProcessingClass("summaryProcessing")
    readonly property string transcriptionClassId: firstProcessingClass("transcribing")
    readonly property string activityKind: rec.status === "Error de inicio" ? "error" : activelyRecording ? "recording" : pendingTranscription ? "transcription" : summaryRunning ? "summary" : waitingSchedule ? "auto" : rec.active ? "starting" : rec.loading ? "loading" : !rec.modelReady ? "error" : "idle"
    readonly property var activityStyle: theme.activity[activityKind]
    readonly property string activityLabel: activityKind === "recording" ? "Grabando" : activityKind === "transcription" ? "Transcribiendo" : activityKind === "summary" ? "Resumiendo" : activityKind === "auto" ? "Automático en espera" : activityKind === "starting" ? "Iniciando captura" : activityKind === "loading" ? preparationLabel : activityKind === "error" ? recordingLabel : "En espera"
    readonly property string activityClassId: activityKind === "transcription" ? transcriptionClassId : activityKind === "summary" ? summaryClassId : ""
    readonly property string activityDescription: activityKind === "summary" ? (classSubject(summaryClassId) || "Generando apuntes") : activityKind === "transcription" ? (classSubject(transcriptionClassId) || "Procesando audio pendiente") : recordingDetail
    readonly property bool quickStatusPanel: dash.appearance.statusPanel !== "compact"
    readonly property string nextClassText: dash.nextClass && dash.nextClass.subject ? dash.nextClass.dayText + " · " + dash.nextClass.start + "\n" + dash.nextClass.subject : "Sin próximas franjas"
    readonly property string primaryStatusAction: activityKind === "error" ? "Ver registro" : activityKind === "summary" ? (activityClassId ? "Abrir clase" : "Ver resúmenes") : activityKind === "transcription" && activityClassId ? "Ver clase" : rec.active || pendingTranscription ? "Ver grabación" : "Abrir grabadora"
    readonly property string secondaryStatusAction: rec.active ? (waitingSchedule ? "Desactivar automático" : "Detener escucha") : activityKind === "error" ? "Abrir grabadora" : activityKind === "summary" || activityKind === "transcription" || activityKind === "loading" ? "Ver registro" : dash.schedule.length ? "Activar automático" : "Configurar horario"
    readonly property var concurrentActivities: {
        var result = []
        if (pendingTranscription && activityKind !== "transcription") result.push({label:"Transcribiendo",kind:"transcription"})
        if (summaryRunning && activityKind !== "summary") result.push({label:"Resumiendo",kind:"summary"})
        if (waitingSchedule && activityKind !== "auto") result.push({label:"Automático activo",kind:"auto"})
        return result
    }
    function firstProcessingClass(field) {
        for (var i=0; i<dash.classes.length; i++) if (dash.classes[i][field]) return dash.classes[i].id
        return ""
    }
    function classSubject(cid) {
        for (var i=0; i<dash.classes.length; i++) if (dash.classes[i].id === cid) return dash.classes[i].subject
        return ""
    }
    function openStatusPrimary() {
        if (activityKind === "error") navigate("Registro")
        else if (activityClassId) openClass(activityClassId)
        else if (activityKind === "summary") navigate("Resúmenes")
        else navigate("Grabaciones")
    }
    function openStatusSecondary() {
        if (rec.active) stopDialog.open()
        else if (activityKind === "error") navigate("Grabaciones")
        else if (activityKind === "summary" || activityKind === "transcription" || activityKind === "loading") navigate("Registro")
        else if (!dash.schedule.length) navigate("Horario")
        else if (canStart) autoDialog.open()
    }
    property color warningColor: darkTheme ? "#F8BF72" : "#A35D0D"
    property bool canEdit: !backend.busy && !win.summaryRunning && !rec.active && !rec.draining
    property bool allowClose: false
    property var dayNames: ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    property var dayKeys: ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
    property var colors: ["#2563EB", "#0E9F8E", "#D9468A", "#F08C00", "#4F7A28", "#B45309", "#475569", "#BE185D", "#0369A1", "#64748B"]
    property var pages: [{name:"Inicio",icon:"home"},{name:"Clases",icon:"book"},{name:"Horario",icon:"calendar"},{name:"Grabaciones",icon:"mic"},{name:"Resúmenes",icon:"doc"},{name:"Tareas",icon:"list"},{name:"Exámenes",icon:"check"},{name:"Estadísticas",icon:"chart"},{name:"Ajustes",icon:"settings"},{name:"Registro",icon:"log"}]

    property var desktopPrefs: backend.desktop
    function desktopAction(name) {
        if (name === "record") beginRecording()
        else if (name === "auto") { navigate("Grabaciones"); if (canStart && dash.schedule.length) autoDialog.open() }
        else if (name === "stop") { navigate("Grabaciones"); if (rec.active) stopDialog.open() }
        else if (name === "exit") quitDialog.open()
        else navigate(name)
    }
    function navigate(p) {
        detailOrigin = null
        contextOrigin = null
        if (page === p && (p === "Clases" || p === "Resúmenes")) {
            backend.closeClass(); subjectFilter = ""; libraryAllHistory = false; query = ""; search.text = ""; scroll.contentY = 0
            return
        }
        if (page !== p) {
            backend.closeClass()
            if (p === "Clases" || p === "Resúmenes") { subjectFilter = ""; libraryAllHistory = false }
            page = p
            scroll.contentY = 0
        }
    }
    function navigationSnapshot() {
        var snapshot = {page: page, subject: subjectFilter, query: query,
                        allHistory: libraryAllHistory, y: scroll.contentY,
                        classId: backend.requestedClassId || detail.id || "",
                        detailOrigin: detailOrigin, contextOrigin: contextOrigin}
        var item = pageLoader.item
        if (item && (page === "Tareas" || page === "Exámenes")) {
            snapshot.taskFilters = {group: item.selectedGroup, status: item.statusIndex, date: item.dateIndex}
        }
        if (item && page === "Horario") snapshot.scheduleDay = item.selectedDay
        return snapshot
    }
    function restoreNavigation(origin, restoreClass) {
        if (!origin) return
        contextOrigin = origin.contextOrigin || null
        detailOrigin = restoreClass ? origin.detailOrigin || null : null
        if (restoreClass && origin.classId) backend.openClass(origin.classId)
        page = origin.page
        subjectFilter = origin.subject
        query = origin.query
        search.text = origin.query
        libraryAllHistory = origin.allHistory
        Qt.callLater(function() {
            if (win.page !== origin.page) return
            var item = pageLoader.item
            if (item && origin.taskFilters) {
                item.selectedGroup = origin.taskFilters.group
                item.statusIndex = origin.taskFilters.status
                item.dateIndex = origin.taskFilters.date
            }
            if (item && origin.scheduleDay !== undefined) item.selectedDay = origin.scheduleDay
            if (!backend.requestedClassId && !detail.id)
                scroll.contentY = Math.max(0, Math.min(origin.y, scroll.contentHeight-scroll.height))
        })
    }
    function openContextPage(p) {
        if (page === p) return
        var origin = navigationSnapshot()
        navigate(p)
        contextOrigin = origin
    }
    function backFromContext() {
        if (!contextOrigin || (contextOrigin.classId && backend.busy)) return
        var origin = contextOrigin
        backend.closeClass()
        restoreNavigation(origin, true)
    }
    function openSettings(section) {
        openContextPage("Ajustes")
        Qt.callLater(function() { if (page === "Ajustes" && pageLoader.item) pageLoader.item.goToSection(section) })
    }
    function openClass(id) {
        if (backend.busy || !id) return
        if (!backend.requestedClassId && !detail.id) {
            detailOrigin = navigationSnapshot()
        }
        var destination = page === "Resúmenes" ? "Resúmenes" : "Clases"
        if (destination !== page || (subjectFilter && !dash.classes.some(function(c){return c.id===id && c.subjectId===subjectFilter}))) {
            subjectFilter = ""
            libraryAllHistory = false
        }
        // Publish the requested detail before changing pages. The library
        // immediately displays its loading state instead of the overview.
        backend.openClass(id)
        page = destination
        scroll.contentY = 0
    }
    function backFromClass() {
        var origin = detailOrigin
        detailOrigin = null
        backend.closeClass()
        if (origin) restoreNavigation(origin, false)
        else scroll.contentY = 0
    }
    function classBackLabel() {
        if (detailOrigin) {
            if (detailOrigin.page === "Clases") return detailOrigin.subject ? "Volver a la asignatura" : "Volver a Mis clases"
            return "Volver a " + detailOrigin.page.toLowerCase()
        }
        return page === "Resúmenes" ? "Volver a resúmenes" : subjectFilter ? "Volver a la asignatura" : "Volver a Mis clases"
    }
    // Human-readable counts in prose and captions, not numerical metrics.
    function countLabel(count, singular, plural) {
        var n = Number(count) || 0
        return n > 0 ? n + " " + (n === 1 ? singular : plural) : "No hay " + plural
    }
    function subjectAudioLabel(subject) {
        return countLabel(subject.classCount, "clase grabada", "clases grabadas") + (subject.classCount > 0 ? " · " + (subject.duration || "0 min") + " de audio" : "")
    }
    function subjectPendingLabel(subject) {
        if (!subject.pendingCount && !subject.examCount) return "No hay tareas ni exámenes pendientes"
        return countLabel(subject.pendingCount, "tarea pendiente", "tareas pendientes") + " · " + (subject.examCount ? countLabel(subject.examCount, "examen pendiente", "exámenes pendientes") : "Sin exámenes pendientes")
    }
    function clock(seconds) {
        var n = Math.max(0, seconds || 0)
        return [Math.floor(n/3600), Math.floor(n/60)%60, Math.floor(n)%60].map(function(x){return ("0"+x).slice(-2)}).join(":")
    }
    function idx(items, value, key) {
        for (var i=0; i<items.length; i++) if ((key ? items[i][key] : items[i]) === value) return i
        return -1
    }
    function filteredClasses(readyOnly) {
        var out=[], q=query.toLocaleLowerCase().trim()
        for (var i=0;i<dash.classes.length;i++) {
            var c=dash.classes[i]
            if ((!readyOnly || c.ready || c.summaryProcessing || (backend.summarizing && backend.summaryTarget===c.id)) && (!subjectFilter || c.subjectId === subjectFilter) && (!q || (c.title+" "+c.subject+" "+c.date).toLocaleLowerCase().indexOf(q)>=0)) out.push(c)
        }
        return out
    }
    function classStatus(item) {
        return backend.summarizing && backend.summaryTarget === item.id ? "Resumiendo" : (item.status || "Pendiente")
    }
    function statusTint(label) {
        if (label === "Resumen listo") return "#16834D"
        if (label === "Resumiendo" || label === "Generando…" || label === "Generando resumen" || label === "En cola" || label === "Preparando modelo" || label === "Comprobando modelo" || label === "Descargando modelo" || label === "Cargando modelo") return "#B87918"
        if (label === "En curso" || label === "Transcribiendo") return "#C85A1C"
        if (label === "Pendiente") return "#54657B"
        if (label === "Error" || label === "Modelo no disponible") return "#B42334"
        return "#54657B"
    }
    function subjectDialogFor(s, startAfter) {
        subjectEdit.startAfter = !!startAfter
        subjectEdit.sid = s ? s.id : ""
        subjectName.text = s ? s.name : ""
        subjectEdit.chosenColor = s ? s.color : colors[dash.subjects.length % colors.length]
        subjectEdit.open()
    }
    function beginRecording() {
        if (!win.canStart) { navigate("Grabaciones"); return }
        navigate("Grabaciones")
        if (!dash.subjects.length) { subjectDialogFor(null,true); return }
        modeDialog.changing=false; recordSubject.currentIndex=0; modeDialog.open()
    }
    function startForSubject(id) {
        navigate("Grabaciones")
        if (rec.active) { modeDialog.changing=true; recordSubject.currentIndex=Math.max(0,idx(dash.subjects,id,"id")); modeDialog.open() }
        else if (win.canStart) { modeDialog.changing=false; recordSubject.currentIndex=Math.max(0,idx(recordSubject.model,id,"id")); modeDialog.open() }
    }
    function scheduleDialogFor(s) {
        if (!dash.subjects.length) { subjectDialogFor(null); return }
        scheduleEdit.slotIndex = s ? s.index : -1
        slotDay.currentIndex = s ? s.dayIndex : dash.todayIndex
        slotStart.text = s ? s.start : "09:00"
        slotEnd.text = s ? s.end : "10:00"
        slotSubject.currentIndex = s ? Math.max(0,idx(dash.subjects,s.subjectId,"id")) : 0
        slotRoom.text = s ? s.room : ""
        scheduleEdit.open()
    }
    function requestDeletion(kind, itemId, slotIndex) {
        confirmDelete.kind = kind
        if (kind === "slot") confirmDelete.slotIndex = slotIndex
        else confirmDelete.itemId = itemId
        confirmDelete.open()
    }
    function requestMoveClass(classId, subjectId) {
        moveDialog.classId = classId
        movePicker.currentIndex = Math.max(0, idx(dash.subjects, subjectId, "id"))
        moveDialog.open()
    }
    function requestRecordingStop() { stopDialog.open() }
    function requestSubjectChange() {
        modeDialog.changing = true; recordSubject.currentIndex = 0; modeDialog.open()
    }
    function requestAutomaticRecording() { autoDialog.open() }
    function requestScheduleImport() { importDialog.open() }
    function requestRegeneration() { regenerate.open() }
    function setLibraryQuery(value) { win.query = value; search.text = value }
    function selectLibrarySubject(id) {
        win.subjectFilter = id
        win.setLibraryQuery("")
        win.libraryAllHistory = false
        scroll.contentY = 0
    }
    function requestScheduleAt(dayIndex, minute) {
        if (!dash.subjects.length) { subjectDialogFor(null); return }
        scheduleDialogFor(null); slotDay.currentIndex = dayIndex
        slotStart.text = ("0"+Math.floor(minute/60)).slice(-2)+":00"
        slotEnd.text = minute===1380 ? "23:59" : ("0"+Math.floor((minute+60)/60)).slice(-2)+":00"
    }
    onClosing: function(event) { if (!allowClose && backend) { event.accepted=false; backend.requestClose() } }
    onVisibilityChanged: function() {
        if (backend) backend.visible(win.visibility !== Window.Minimized && win.visibility !== Window.Hidden)
    }
    Shortcut { sequence: "Ctrl+K"; onActivated: { search.forceActiveFocus(); search.selectAll() } }
    Shortcut { sequence: "Ctrl+1"; onActivated: navigate("Inicio") }
    Shortcut { sequence: "Ctrl+2"; onActivated: navigate("Grabaciones") }
    Shortcut { sequence: "Ctrl+Q"; onActivated: quitDialog.open() }

    component JIcon : Shared.JIcon { themeWindow: win }
    component Small : Shared.Small { themeWindow: win }
    component Body : Shared.Body { themeWindow: win }
    component Head : Shared.Head { themeWindow: win; headingFont: displayFont }
    component JButton : Widgets.JButton { themeWindow: win; buttonFont: uiFont }
    component JField : Shared.JField { themeWindow: win }
    component JArea : Shared.JArea { themeWindow: win }
    component JCheck : Shared.JCheck { themeWindow: win }
    component DesktopSwitch : Switch {
        id: desktopSwitch
        property string preference: ""
        Layout.fillWidth: true
        spacing: 10; padding: 2; implicitHeight: Math.max(34, contentItem.implicitHeight+4)
        opacity: enabled ? 1 : .55
        onToggled: { if (preference) backend.setDesktopPreference(preference, checked) }
        indicator: Rectangle {
            x: desktopSwitch.leftPadding; y: (desktopSwitch.height-height)/2
            width: 42; height: 24; radius: 12
            color: desktopSwitch.checked ? win.accent : win.theme.switchOff
            border.width: desktopSwitch.visualFocus ? 2 : 0; border.color: win.blue
            Rectangle { width: 18; height: 18; radius: 9; y: 3; x: 3 + 18*desktopSwitch.visualPosition; color: desktopSwitch.checked ? win.accentForeground : "white"; Behavior on x { NumberAnimation { duration: 120 } } }
        }
        contentItem: Label { text: desktopSwitch.text; color: desktopSwitch.enabled ? win.ink : win.mute; font: desktopSwitch.font; leftPadding: desktopSwitch.indicator.width+desktopSwitch.spacing; verticalAlignment: Text.AlignVCenter; wrapMode: Text.Wrap; textFormat: Text.PlainText }
        background: Rectangle { radius: 9; color: desktopSwitch.enabled && desktopSwitch.hovered ? win.hoverColor : "transparent" }
    }
    component AutoSummaryControl : Widgets.AutoSummaryControl { themeWindow: win; pageBackend: backend }
    component JCombo : Shared.JCombo { themeWindow: win }
    component JSpin : Shared.JSpin { themeWindow: win }
    component MarginTile : Rectangle {
        id: tile
        property string label: ""
        property alias value: stepper.value
        Layout.fillWidth: true; Layout.preferredWidth: 1
        implicitWidth: 164; implicitHeight: marginContent.implicitHeight + 20
        radius: 12; color: win.paper; border.width: 0
        ColumnLayout {
            id: marginContent
            anchors.fill: parent; anchors.margins: 10; spacing: 8
            Body { text: tile.label; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; font.weight: Font.Medium }
            JSpin {
                id: stepper; objectName: tile.objectName + "Spin"
                from: 0; to: 120; editable: true
                Accessible.name: tile.label + " (minutos)"
                Layout.fillWidth: true; Layout.maximumWidth: 168; Layout.alignment: Qt.AlignHCenter
            }
        }
    }
    component JDialog : Dialog {
        id: panel
        popupType: Popup.Item
        padding: 20
        property bool countedModal: false
        onVisibleChanged: {
            var next = visible && modal
            if (next !== countedModal) {
                win.modalDepth = Math.max(0, win.modalDepth + (next ? 1 : -1))
                countedModal = next
            }
        }
        background: Rectangle { color: win.surface; radius: 20; border.width: 0; SoftShadow {} }
        header: Label { text: panel.title; color: win.ink; font.family: displayFont; font.pixelSize: 21; font.weight: Font.DemiBold; padding: 20; bottomPadding: 5; wrapMode: Text.Wrap }
        footer: DialogButtonBox { spacing: 9; padding: 16; alignment: Qt.AlignRight; delegate: JButton { primary: DialogButtonBox.buttonRole === DialogButtonBox.AcceptRole } background: Rectangle { color: "transparent" } }
        Overlay.modal: Item {
            // Keep the modal input barrier, but leave the status bar visually untouched.
            Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: Math.max(0,parent.height-activityBar.height); color: win.darkTheme ? "#99152237" : "#99F0F5FC" }
        }
        Component.onCompleted: {
            var ok = standardButton(Dialog.Ok); if (ok) ok.text = "Aceptar"
            var save = standardButton(Dialog.Save); if (save) save.text = "Guardar"
            var cancel = standardButton(Dialog.Cancel); if (cancel) cancel.text = "Cancelar"
        }
    }
    component PermissionDialog : JDialog {
        id: permission
        width: Math.min(640,win.width-40)
        padding: 18
        header: Item {
            implicitHeight: warningHeader.implicitHeight+24
            RowLayout {
                id: warningHeader
                anchors.fill: parent
                anchors.leftMargin: 20; anchors.rightMargin: 20; anchors.topMargin: 17; anchors.bottomMargin: 7
                spacing: 10
                JIcon { symbol: "shield-alert"; tint: win.darkTheme ? "#FFD08A" : "#B45309"; Layout.preferredWidth: 24; Layout.preferredHeight: 24 }
                Label { text: permission.title; color: win.ink; font.family: displayFont; font.pixelSize: 21; font.weight: Font.DemiBold; wrapMode: Text.Wrap; Layout.fillWidth: true }
            }
        }
        footer: DialogButtonBox {
            spacing: 9; padding: 14; alignment: Qt.AlignRight
            buttonLayout: DialogButtonBox.MacLayout
            delegate: JButton { primary: DialogButtonBox.buttonRole === DialogButtonBox.AcceptRole }
            background: Rectangle { color: "transparent" }
        }
    }
    component Avatar : Item {
        id: avatar
        property int size: 38
        implicitWidth: size; implicitHeight: size
        Rectangle {
            id: circle
            objectName: "avatarCircle"
            anchors.centerIn: parent
            width: Math.min(avatar.size, avatar.width, avatar.height)
            height: width; radius: width/2
            color: win.accent
            Label { anchors.centerIn: parent; text: (cfg.name || dash.name || "E").charAt(0).toUpperCase(); textFormat: Text.PlainText; color: win.accentForeground; font.weight: Font.Bold; font.pixelSize: circle.width*.42; visible: !avatarPhoto.visible }
            Image { id: avatarPhoto; anchors.fill: parent; source: cfg.avatarUrl || ""; sourceSize.width: 256; sourceSize.height: 256; visible: status===Image.Ready; fillMode: Image.PreserveAspectFit; asynchronous: true }
        }
    }
    component SoftShadow : Widgets.SoftShadow { themeWindow: win }
    component JMenuItem : Widgets.JMenuItem { themeWindow: win }
    component JMenu : Widgets.JMenu { themeWindow: win }
    component Card : Widgets.Card { themeWindow: win }
    component SaveNotice : Rectangle {
        id: notice
        property bool pending: false
        property string confirmation: ""
        visible: pending || confirmation !== ""
        Layout.fillWidth: true
        readonly property color noticeColor: pending ? (win.darkTheme ? "#F8BF72" : "#854A08") : (win.darkTheme ? "#9CE3B7" : "#17633A")
        readonly property string noticeIcon: pending ? "circle-alert" : "check"
        implicitHeight: Math.max(noticeText.implicitHeight, 18) + 18
        radius: 9; border.width: 0
        color: win.blend(win.surface, noticeColor, win.darkTheme ? .12 : .08)
        RowLayout {
            anchors.fill: parent; anchors.margins: 9; spacing: 8
            JIcon { symbol: notice.noticeIcon; tint: notice.noticeColor; Layout.preferredWidth: 18; Layout.preferredHeight: 18; Layout.alignment: Qt.AlignVCenter }
            Small { id: noticeText; text: notice.pending ? "Tienes cambios sin guardar. Pulsa Guardar para aplicarlos." : notice.confirmation; color: notice.noticeColor; Layout.fillWidth: true; Layout.alignment: Qt.AlignVCenter }
        }
        function saved(message) { confirmation=message; confirmationTimer.restart() }
        Timer { id: confirmationTimer; interval: 4500; onTriggered: notice.confirmation="" }
    }
    component AdvancedOptions : Rectangle {
        id: advanced
        default property alias content: advancedBody.data
        property string description: ""
        property bool expanded: false
        Layout.fillWidth: true
        radius: 12; color: win.disclosureColor; border.width: 0
        implicitHeight: advancedLayout.implicitHeight + 20
        ColumnLayout {
            id: advancedLayout
            anchors.fill: parent; anchors.margins: 10; spacing: 10
            Button {
                id: advancedHeader
                Layout.fillWidth: true; implicitHeight: advancedHeaderContent.implicitHeight+12
                onClicked: advanced.expanded = !advanced.expanded
                background: Rectangle { radius: 8; color: advancedHeader.down ? win.pressedColor : advancedHeader.hovered ? win.hoverColor : "transparent"; border.width: advancedHeader.visualFocus ? 2 : 0; border.color: win.controlInk }
                contentItem: RowLayout {
                    id: advancedHeaderContent
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 3
                        Body { text: "Opciones avanzadas"; font.weight: Font.DemiBold; Layout.fillWidth: true }
                        Small { text: advanced.description; Layout.fillWidth: true }
                    }
                    Chevron { strokeColor: win.mute; expanded: advanced.expanded; Layout.alignment: Qt.AlignVCenter }
                }
            }
            Separator { visible: advanced.expanded }
            ColumnLayout { id: advancedBody; Layout.fillWidth: true; spacing: 10; visible: advanced.expanded }
        }
    }
    component Section : Shared.Section { themeWindow: win }
    component Pill : Widgets.Pill { themeWindow: win }
    component Empty : Widgets.Empty { themeWindow: win }
    component SkeletonBlock : Shared.SkeletonBlock { themeWindow: win }
    component Separator : Widgets.Separator { themeWindow: win }
    component PageTitle : Widgets.PageTitle { themeWindow: win; headingFont: displayFont }
    component TaskRow : Widgets.TaskRow { themeWindow: win; buttonFont: uiFont; pageBackend: backend }

    footer: Rectangle {
        id: activityBar
        objectName: "activityBar"
        color: win.activityStyle.background
        implicitHeight: 28
        RowLayout {
            anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 14; spacing: 10
            Rectangle { width: 8; height: 8; radius: 4; color: win.activityStyle.foreground; Layout.alignment: Qt.AlignVCenter }
            Small { objectName: "activityBarLabel"; text: win.activityLabel; color: win.activityStyle.foreground; font.weight: Font.DemiBold; Layout.alignment: Qt.AlignVCenter }
            Small { visible: win.activelyRecording; text: win.clock(rec.seconds); color: "#E5EDF8"; Layout.alignment: Qt.AlignVCenter }
            Repeater {
                model: win.concurrentActivities
                RowLayout {
                    required property var modelData
                    spacing: 5
                    Rectangle { width: 5; height: 5; radius: 3; color: win.theme.activity[modelData.kind].foreground }
                    Small { text: modelData.label; color: win.theme.activity[modelData.kind].foreground; Layout.alignment: Qt.AlignVCenter }
                }
            }
            Item { Layout.fillWidth: true }
            Small { visible: (rec.pending || 0)>0; text: "Cola: "+rec.pending; color: "#C2D0E2"; Layout.alignment: Qt.AlignVCenter }
            Small { text: "Whisper local · "+(rec.loading ? "Preparando" : rec.modelReady ? "Listo" : "No disponible"); color: "#C2D0E2"; Layout.alignment: Qt.AlignVCenter }
            Button {
                id: footerLog
                objectName: "footerLog"
                text: "Registro"; font.family: uiFont; font.pixelSize: 12; font.weight: Font.DemiBold
                implicitHeight: 24; Layout.preferredHeight: 24; Layout.maximumHeight: 24; padding: 3; leftPadding: 8; rightPadding: 8
                Layout.alignment: Qt.AlignVCenter
                contentItem: RowLayout {
                    spacing: 6
                    JIcon { symbol: "log"; tint: "#C2D0E2"; Layout.preferredWidth: 13; Layout.preferredHeight: 13 }
                    Label { text: footerLog.text; color: "#F2F5FA"; font: footerLog.font; verticalAlignment: Text.AlignVCenter }
                }
                background: Rectangle { radius: 8; color: footerLog.hovered || footerLog.down ? Qt.rgba(1,1,1,.10) : "transparent"; border.width: footerLog.visualFocus ? 2 : 0; border.color: "#C2D0E2" }
                onClicked: navigate("Registro")
            }
        }
    }
    ThemeTransition {
        id: themeTransition
        objectName: "themeTransition"
        anchors.fill: mainScene
        scene: mainScene
        incoming: backend.appearance
        motion: dash.appearance.skyMotion !== false && win.visible && win.visibility !== Window.Minimized
        onPaletteReady: function(value) { win.theme = value }
    }
    RowLayout {
        id: mainScene
        anchors.fill: parent; spacing: 0
        layer.enabled: win.modalBlur && GraphicsInfo.api !== GraphicsInfo.Software && GraphicsInfo.api !== GraphicsInfo.Unknown
        // Full-size source texture, moderate blur, and a separate translucent tint.
        layer.smooth: true
        layer.effect: MultiEffect { blurEnabled: true; blurMax: 28; blur: .82; autoPaddingEnabled: false }
        Rectangle {
            Layout.preferredWidth: 216; Layout.fillHeight: true
            color: win.sidebar
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 15; spacing: 5
                RowLayout {
                    Layout.topMargin: 6; Layout.bottomMargin: 10; spacing: 8
                    JIcon { symbol: "sun"; Layout.preferredWidth: 25; Layout.preferredHeight: 25 }
                    Head { text: "estudio"; font.pixelSize: 27 }
                }
                ScrollView {
                    id: sideNavigation
                    Layout.fillWidth: true; Layout.fillHeight: true
                    clip: true; contentWidth: availableWidth
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    ScrollBar.vertical.policy: ScrollBar.AsNeeded
                    ColumnLayout {
                        width: sideNavigation.availableWidth; spacing: 5
                        Repeater {
                            model: win.pages
                            ItemDelegate {
                                id: nav
                                required property var modelData
                                objectName: "navigationItem-" + modelData.name
                                Layout.fillWidth: true; implicitHeight: 36
                                leftPadding: 12; rightPadding: 9; topPadding: 0; bottomPadding: 0
                                text: modelData.name
                                highlighted: win.page === modelData.name
                                onClicked: win.navigate(modelData.name)
                                Accessible.name: text
                                contentItem: Item {
                                    implicitWidth: navRow.implicitWidth; implicitHeight: navRow.implicitHeight
                                    RowLayout {
                                        id: navRow
                                        anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                        height: implicitHeight; spacing: 10
                                        JIcon { objectName: "navigationIcon"; symbol: nav.modelData.icon; tint: nav.highlighted ? win.theme.selectedInk : win.mute; Layout.preferredWidth: 18; Layout.preferredHeight: 18; Layout.alignment: Qt.AlignVCenter }
                                        Body { objectName: "navigationLabel"; text: nav.text; color: nav.highlighted ? win.theme.selectedInk : win.ink; font.weight: nav.highlighted ? Font.Bold : Font.Medium; Layout.fillWidth: true; Layout.alignment: Qt.AlignVCenter; verticalAlignment: Text.AlignVCenter; wrapMode: Text.NoWrap; elide: Text.ElideRight }
                                        Rectangle { visible: nav.text === "Grabaciones" && rec.active; color: win.activelyRecording ? "#E5484D" : win.sun; Layout.preferredWidth: 8; Layout.preferredHeight: 8; Layout.alignment: Qt.AlignVCenter; radius: 4 }
                                    }
                                }
                                background: Rectangle { radius: 9; color: nav.highlighted ? win.selectedColor : nav.hovered ? win.hoverColor : "transparent"; border.color: nav.visualFocus ? win.controlInk : "transparent"; border.width: nav.visualFocus ? 2 : 0 }
                            }
                        }
                    }
                }
                ActivityPanel {
                    id: statusPanel
                    objectName: "statusPanel"
                    Layout.fillWidth: true; Layout.topMargin: 5
                    paletteData: win.theme; uiFamily: uiFont
                    color: win.activelyRecording ? win.recordBg : win.surface
                    quick: win.quickStatusPanel
                    kind: win.activityKind; activityLabel: win.activityLabel; description: win.activityDescription
                    dotColor: win.darkTheme ? win.activityStyle.foreground : win.activityKind === "idle" ? win.mute : win.activityKind === "auto" ? win.teal : win.activityKind === "recording" || win.activityKind === "error" ? win.dangerColor : win.activityKind === "transcription" ? "#087EA4" : win.warningColor
                    nextClassText: dash.nextClass && dash.nextClass.subject ? "Próxima franja · " + win.nextClassText : win.nextClassText
                    modelText: (cfg.model ? "Whisper: "+cfg.model : "Whisper local") + (cfg.localSummaries && cfg.providerName ? " · "+cfg.providerName : cfg.providerName ? " · Sin IA local" : "")
                    primaryText: win.primaryStatusAction; secondaryText: win.secondaryStatusAction
                    primaryEnabled: !win.activityClassId || !backend.busy
                    secondaryEnabled: rec.active ? !backend.busy : win.activityKind !== "idle" || !dash.schedule.length || win.canStart
                    secondaryDanger: !!rec.active
                    onPrimaryRequested: win.openStatusPrimary()
                    onSecondaryRequested: win.openStatusSecondary()
                    property Item shadowItem: SoftShadow { parent: statusPanel; opacity: win.darkTheme ? .65 : .55 }
                }
            }
        }
        Item {
            Layout.fillWidth: true; Layout.fillHeight: true
            SkyScene {
                objectName: "mainSkyScene"
                anchors.fill: parent; skyState: dash.sky
                motion: dash.appearance.skyMotion !== false; lightning: !!dash.appearance.lightning
                running: win.visible && win.visibility !== Window.Minimized
            }
            ColumnLayout {
                anchors.fill: parent; spacing: 0
                RowLayout {
                    Layout.fillWidth: true; Layout.topMargin: 17; Layout.leftMargin: 25; Layout.rightMargin: 25; Layout.bottomMargin: 9; spacing: 12
                    Small { text: dash.dateLabel+" · "+dash.timeLabel; color: win.skyMuted; font.pixelSize: 13; Layout.fillWidth: true }
                    Rectangle {
                        Layout.preferredWidth: Math.min(300,win.width*.24); implicitHeight: 35; radius: 17; color: win.surface; border.color: search.activeFocus ? win.blue : win.inputBorder; border.width: search.activeFocus ? 2 : 1
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 10; spacing: 5
                            JIcon { symbol: "search"; Layout.preferredWidth: 16; Layout.preferredHeight: 16 }
                            JField { id: search; Layout.fillWidth: true; placeholderText: "Buscar en tus clases…"; font.pixelSize: 12; padding: 3; background: null; onTextEdited: {win.query=text; if (text.length) {win.detailOrigin=null;win.contextOrigin=null;backend.closeClass();if(win.page!=="Clases")win.navigate("Clases");win.subjectFilter="";win.libraryAllHistory=false}} }
                            Small { text: "Ctrl K"; font.pixelSize: 10 }
                        }
                    }
                    Button {
                        id: profileButton
                        objectName: "profileButton"
                        Layout.preferredWidth: 40; Layout.preferredHeight: 40
                        Accessible.name: "Perfil y cuenta de IA"; hoverEnabled: true
                        padding: 2
                        contentItem: Avatar { size: 36 }
                        background: Rectangle { radius: 21; color: profileButton.hovered ? win.hoverColor : "transparent"; border.color: profileButton.visualFocus ? win.blue : "transparent"; border.width: profileButton.visualFocus ? 2 : 0 }
                        onHoveredChanged: { if (hovered) { profileLeave.stop(); profileDelay.restart() } else { profileDelay.stop(); profileLeave.restart() } }
                        onClicked: {
                            profileDelay.stop()
                            profileLeave.stop()
                            profilePanel.close()
                            win.openSettings("profile")
                        }
                        TapHandler {
                            acceptedButtons: Qt.RightButton
                            onTapped: {
                                profileDelay.stop()
                                profileLeave.stop()
                                if (profilePanel.visible && profilePanel.pinned) {
                                    profilePanel.close()
                                } else {
                                    profilePanel.pinned = true
                                    profilePanel.open()
                                }
                            }
                        }
                    }
                    Timer { id: profileDelay; interval: 180; onTriggered: { if(profileButton.hovered && !profilePanel.visible) { profilePanel.pinned=false; profilePanel.open() } } }
                    Timer { id: profileLeave; interval: 450; onTriggered: { if(!profilePanel.pinned && !profileButton.hovered && !profileHover.hovered) profilePanel.close() } }
                }
                Rectangle {
                    visible: rec.active || rec.draining
                    Layout.fillWidth: true; Layout.leftMargin: 25; Layout.rightMargin: 25; Layout.bottomMargin: 6
                    implicitHeight: 52; radius: 12
                    color: win.activelyRecording ? win.recordBg : win.surface
                    border.width: 0
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 9; spacing: 10
                        Rectangle { width: 9; height: 9; radius: 5; color: win.activelyRecording ? "#E5484D" : win.sun }
                        Body { text: win.recordingLabel; font.weight: Font.Bold; color: win.activelyRecording ? win.recordColor : win.ink }
                        Small { text: win.recordingDetail; Layout.fillWidth: true; elide: Text.ElideRight; maximumLineCount: 1 }
                        JButton { text: "Ver grabación"; implicitHeight: 32; visible: win.page!=="Grabaciones"; onClicked: navigate("Grabaciones") }
                        JButton { text: win.waitingSchedule ? "Desactivar" : "Detener"; danger: true; implicitHeight: 32; enabled: rec.active && !backend.busy; onClicked: stopDialog.open() }
                    }
                }
                Flickable {
                    id: scroll
                    objectName: "pageScroll"
                    Layout.fillWidth: true; Layout.fillHeight: true
                    clip: true
                    layer.enabled: pageFade.active
                    layer.sourceRect: Qt.rect(0, 0, width, height)
                    layer.smooth: true
                    layer.effect: pageFade.effect
                    contentWidth: width
                    contentHeight: pageColumn.implicitHeight
                    flickableDirection: Flickable.VerticalFlick
                    boundsBehavior: Flickable.StopAtBounds
                    WheelHandler {
                        target: null
                        acceptedDevices: PointerDevice.Mouse
                        acceptedModifiers: Qt.NoModifier
                        orientation: Qt.Vertical
                        enabled: scroll.hasOverflow && !win.liveScrollHovered
                        onWheel: function(event) {
                            // One conventional wheel notch is 120 angle units.
                            // Preserve pixel-precise input without multiplying it.
                            var delta = event.pixelDelta.y || event.angleDelta.y * 90 / 120
                            if (!delta) { event.accepted = false; return }
                            scroll.cancelFlick()
                            scroll.contentY = Math.max(0, Math.min(scroll.contentHeight-scroll.height, scroll.contentY-delta))
                            event.accepted = true
                        }
                    }
                    readonly property bool hasOverflow: height > 0 && contentHeight > height + 0.5
                    // The existing 25 px page margin is the scrollbar gutter.
                    // Keep the content width stable when the scrollbar appears.
                    ScrollBar.vertical: ScrollBar {
                        id: verticalBar
                        objectName: "pageScrollBar"
                        // Use the entire gutter as hit area, not as the visible track.
                        width: 25
                        padding: 8; topPadding: 6; bottomPadding: 6
                        policy: scroll.hasOverflow ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
                        visible: scroll.hasOverflow
                        interactive: true
                        hoverEnabled: true
                        opacity: 1
                        minimumSize: Math.min(1, 28 / Math.max(1, height - topPadding - bottomPadding))
                        background: Item {
                            Rectangle {
                                objectName: "pageScrollTrack"
                                anchors.horizontalCenter: parent.horizontalCenter
                                anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.topMargin: 6; anchors.bottomMargin: 6
                                width: 10; radius: width / 2
                                color: win.theme.scrollTrackInk
                                opacity: verticalBar.hovered || verticalBar.pressed ? win.theme.scrollTrackActiveOpacity : win.theme.scrollTrackOpacity
                            }
                        }
                        contentItem: Rectangle {
                            objectName: "pageScrollThumb"
                            implicitWidth: 9; implicitHeight: 28
                            radius: width / 2
                            color: verticalBar.pressed ? win.blend(win.scrollAccent, win.skyText, .18) : verticalBar.hovered ? win.blend(win.scrollAccent, win.skyText, .08) : win.scrollAccent
                            opacity: 1
                        }
                        Accessible.name: "Desplazamiento vertical de la sección"
                    }
                    ColumnLayout {
                        id: pageColumn
                        width: scroll.width; height: implicitHeight; spacing: 0
                        Loader {
                            id: pageLoader
                            Layout.fillWidth: true; Layout.leftMargin: 25; Layout.rightMargin: 25; Layout.bottomMargin: 24; Layout.topMargin: 6
                            sourceComponent: backend.initializing ? initialLoadingPage : win.page === "Inicio" ? homePage : win.page === "Horario" ? schedulePage : win.page === "Grabaciones" ? recordingPage : win.page === "Tareas" || win.page === "Exámenes" ? taskPage : win.page === "Estadísticas" ? statsPage : win.page === "Ajustes" ? settingsPage : win.page === "Registro" ? logPage : libraryPage
                        }
                    }
                }
                ScrollEdgeFade {
                    id: pageFade
                    objectName: "pageScrollFade"
                    viewport: scroll
                    scrollbarGutter: verticalBar.width
                }

            }
        }
    }


    Popup {
        id: profilePanel
        objectName: "profilePanel"
        popupType: Popup.Item
        parent: profileButton
        property bool pinned: false
        width: Math.min(350,win.width-40); padding: 17
        height: profileContent.implicitHeight+2*padding
        x: profileButton.width-width
        y: profileButton.height+5
        focus: pinned
        onOpened: profileLeave.stop()
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
        onClosed: pinned=false
        background: Rectangle { color: win.surface; radius: 18; SoftShadow {} }
        contentItem: ColumnLayout {
            id: profileContent
            spacing: 13
            HoverHandler { id: profileHover; onHoveredChanged: { if(!hovered) profileLeave.restart(); else profileLeave.stop() } }
            RowLayout {
                Layout.fillWidth: true; spacing: 12
                Avatar { size: 52; Layout.preferredWidth: 52; Layout.preferredHeight: 52 }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 3
                    Head { text: cfg.name || dash.name || "Tu perfil"; font.pixelSize: 19; Layout.fillWidth: true }
                    Small { text: cfg.studies || dash.studies || "Estudios sin configurar"; Layout.fillWidth: true }
                }
            }
            Separator {}
            Body { text: "Proveedor de IA"; font.weight: Font.DemiBold }
            Body { text: cfg.providerName || "Sin configurar"; Layout.fillWidth: true }
            Small { text: cfg.providerInfo || "Configuración pendiente"; Layout.fillWidth: true }
            JButton { text: "Gestionar cuenta de IA"; symbol: "settings"; Layout.fillWidth: true; primary: true; onClicked: {profilePanel.close(); openSettings("ai")} }
            JButton { text: "Editar perfil"; Layout.fillWidth: true; onClicked: {profilePanel.close(); openSettings("profile")} }
            JButton { text: "Cambiar foto"; enabled: !backend.busy; Layout.fillWidth: true; onClicked: {profilePanel.close(); backend.chooseAvatar()} }
        }
    }

    Component {
        id: initialLoadingPage
        Pages.InitialLoadingPage { windowContext: win; headingFont: displayFont }
    }
    Component {
        id: homePage
        Pages.HomePage { windowContext: win; pageBackend: backend; headingFont: displayFont; buttonFont: uiFont; clockFont: monoFont }
    }

    Component {
        id: recordingPage
        Pages.RecordingPage { windowContext: win; pageBackend: backend; headingFont: displayFont; buttonFont: uiFont; clockFont: monoFont }
    }

    Component {
        id: libraryPage
        Pages.LibraryPage { windowContext: win; pageBackend: backend; headingFont: displayFont; buttonFont: uiFont; clockFont: monoFont }
    }

    Component {
        id: schedulePage
        Pages.SchedulePage { windowContext: win; pageBackend: backend; headingFont: displayFont; buttonFont: uiFont; clockFont: monoFont }
    }

    Component {
        id: taskPage
        Pages.TasksPage { windowContext: win; headingFont: displayFont; pageBackend: backend; buttonFont: uiFont }
    }

    Component {
        id: statsPage
        Pages.StatisticsPage { windowContext: win; headingFont: displayFont; pageBackend: backend; buttonFont: uiFont }
    }

    Component {
        id: settingsPage
        ColumnLayout {
            id: prefs
            spacing: win.cardSpacing
            property bool loaded: false
            property alias cardPreview: mainSkyOptions
            property var options: [{label:"Sin proveedor de resúmenes",provider:"claude",mode:"account"},{label:"ChatGPT · cuenta",provider:"chatgpt",mode:"account"},{label:"Claude API",provider:"claude",mode:"api"},{label:"Gemini API",provider:"gemini",mode:"api"},{label:"Servidor compatible con OpenAI",provider:"openai",mode:"api"}]
            property var chosen: options[Math.max(0,providerPicker.currentIndex)]
            readonly property int savedProviderIndex: cfg.provider==="chatgpt"?1:cfg.provider==="gemini"?3:cfg.provider==="openai"?4:cfg.mode==="cuenta"||!cfg.localSummaries?0:2
            readonly property bool profileDirty: loaded && (profileName.text.trim() !== (cfg.name||"") || profileStudies.text.trim() !== (cfg.studies||""))
            readonly property bool captureDirty: loaded && (voiceModel.currentText !== cfg.model || devicePicker.currentValue !== cfg.device || saveAudio.checked !== !!cfg.saveAudio || startMargin.value !== cfg.startMargin || breakMargin.value !== cfg.breakMargin || endMargin.value !== cfg.endMargin)
            readonly property bool providerDirty: loaded && (providerPicker.currentIndex !== savedProviderIndex || (providerModel.visible && providerModel.text.trim() !== selectedModel()) || (endpoint.visible && endpoint.text.trim() !== (cfg.baseUrl||"")) || (apiKey.visible && apiKey.text.trim() !== ""))
            readonly property bool hubDirty: loaded && hubUrl.text.trim() !== (cfg.hubUrl||"")
            function goToSection(section) {
                var target = section === "profile" ? profileCard : section === "appearance" ? appearanceCard : section === "recording" ? captureCard : section === "acceleration" ? accelerationCard : section === "ai" ? providerCard : section === "notifications" ? notificationCard : appCard
                var flick = scroll
                if (!target || !flick || !flick.contentItem) return
                var offset = target.mapToItem(flick.contentItem,0,0).y
                flick.contentY = Math.max(0, Math.min(offset-8, Math.max(0,flick.contentHeight-flick.height)))
            }
            function selectedModel() {
                return chosen.provider==="chatgpt" ? cfg.chatModel||"" : chosen.provider==="claude" ? cfg.claudeModel||"" : chosen.provider==="gemini" ? cfg.geminiModel||"" : cfg.openaiModel||""
            }
            function initializeFields() {
                if (!cfg.devices) return
                profileName.text=cfg.name||""; profileStudies.text=cfg.studies||""
                voiceModel.currentIndex=Math.max(0,idx(voiceModel.model,cfg.model))
                devicePicker.currentIndex=Math.max(0,idx(cfg.devices,cfg.device,"value"))
                saveAudio.checked=!!cfg.saveAudio
                startMargin.value=cfg.startMargin; breakMargin.value=cfg.breakMargin; endMargin.value=cfg.endMargin
                providerPicker.currentIndex=savedProviderIndex
                providerModel.text=selectedModel(); endpoint.text=cfg.baseUrl||""; hubUrl.text=cfg.hubUrl||""
                loaded=true
            }
            Component.onCompleted: initializeFields()
            Connections {
                target: backend
                function onSettingsChanged() { if (!prefs.loaded) prefs.initializeFields() }
                function onMessage(message, error) {
                    if (error) return
                    if (message === "Perfil guardado.") {
                        profileName.text=cfg.name||""; profileStudies.text=cfg.studies||""
                        profileNotice.saved(message)
                    } else if (message.indexOf("Ajustes guardados.") === 0) {
                        voiceModel.currentIndex=Math.max(0,idx(voiceModel.model,cfg.model))
                        devicePicker.currentIndex=Math.max(0,idx(cfg.devices,cfg.device,"value"))
                        saveAudio.checked=!!cfg.saveAudio
                        startMargin.value=cfg.startMargin; breakMargin.value=cfg.breakMargin; endMargin.value=cfg.endMargin
                        captureNotice.saved(message)
                    } else if (message === "Proveedor guardado.") {
                        providerPicker.currentIndex=prefs.savedProviderIndex
                        providerModel.text=prefs.selectedModel(); endpoint.text=cfg.baseUrl||""; apiKey.text=""
                        providerNotice.saved(message)
                    } else if (message === "Enlace guardado.") {
                        hubUrl.text=cfg.hubUrl||""; hubNotice.saved(message)
                    }
                }
            }
            PageTitle { label: "Ajustes"; description: "Personaliza Estudio sin salir de la aplicación."
                backVisible: !!win.contextOrigin; backEnabled: !win.contextOrigin || !win.contextOrigin.classId || !backend.busy
                backLabel: win.contextOrigin ? "Volver a " + win.contextOrigin.page.toLowerCase() : "Volver"; onBackRequested: win.backFromContext() }
            Flow {
                Layout.fillWidth: true; spacing: 7
                JButton { text: "Perfil"; onClicked: prefs.goToSection("profile") }
                JButton { text: "Apariencia"; onClicked: prefs.goToSection("appearance") }
                JButton { text: "Grabación"; onClicked: prefs.goToSection("recording") }
                JButton { text: "Aceleración"; onClicked: prefs.goToSection("acceleration") }
                JButton { text: "Proveedores de IA"; onClicked: prefs.goToSection("ai") }
                JButton { text: "Aplicación"; onClicked: prefs.goToSection("app") }
                JButton { text: "Notificaciones"; onClicked: prefs.goToSection("notifications") }
            }
            Card {
                id: profileCard
                objectName: "profileSettingsCard"
                pendingChanges: prefs.profileDirty
                Layout.fillWidth: true
                Section { symbol: "settings"; label: "Perfil" }
                RowLayout {
                    Layout.fillWidth: true; spacing: 12
                    Avatar { size: 64; Layout.preferredWidth: 64; Layout.preferredHeight: 64 }
                    ColumnLayout { Layout.fillWidth: true
                        Body { text: "Foto de perfil"; font.weight: Font.DemiBold }
                        Small { text: "Se conserva en este equipo." }
                        RowLayout {
                            JButton { text: "Elegir foto"; enabled: !backend.busy; onClicked: backend.chooseAvatar() }
                            JButton { text: "Quitar foto"; enabled: !backend.busy && !!cfg.avatarUrl; onClicked: backend.removeAvatar() }
                        }
                    }
                }
                Body { text: "Nombre"; font.weight: Font.DemiBold }
                JField { id: profileName; objectName: "profileNameField"; placeholderText: "Tu nombre"; Layout.fillWidth: true; enabled: canEdit }
                Body { text: "Estudios"; font.weight: Font.DemiBold }
                JField { id: profileStudies; objectName: "profileStudiesField"; placeholderText: "Grado, curso…"; Layout.fillWidth: true; enabled: canEdit }
                SaveNotice { id: profileNotice; objectName: "profileSaveNotice"; pending: prefs.profileDirty }
                JButton { objectName: "saveProfileButton"; text: "Guardar perfil"; primary: prefs.profileDirty; enabled: canEdit && prefs.profileDirty; onClicked: backend.saveProfile(profileName.text,profileStudies.text) }
            }
            Card {
                id: appearanceCard
                objectName: "mainAppearanceCard"
                Layout.fillWidth: true
                Section { symbol: "sun"; label: "Apariencia"; caption: win.darkTheme ? "Oscuro" : "Claro" }
                RowLayout {
                    Layout.fillWidth: true; spacing: 12
                    ColumnLayout { Layout.fillWidth: true
                        Body { text: "Tema de la aplicación"; font.weight: Font.DemiBold }
                        JCombo { Layout.fillWidth: true; model: [{label:"Según el cielo",value:"sky"},{label:"Según el sistema",value:"system"},{label:"Claro",value:"light"},{label:"Oscuro",value:"dark"}]; textRole:"label"; valueRole:"value"; currentIndex: Math.max(0,idx(model,dash.appearance.theme,"value")); enabled: !backend.busy; onActivated: backend.setAppearance(currentValue,dash.appearance.accent) }
                    }
                    ColumnLayout { Layout.fillWidth: true
                        Body { text: "Color de acento"; font.weight: Font.DemiBold }
                        JCombo {
                            id: accentPicker
                            objectName: "accentPicker"
                            Layout.fillWidth: true
                            model: [{label:win.theme.systemAccentAvailable ? "Según el sistema" : "Según el sistema (no disponible)",value:"system"},{label:"Azul Jornada",value:"jornada"},{label:"Según el cielo",value:"solar"}]
                            disabledIndexes: win.theme.systemAccentAvailable ? [] : [0]
                            textRole:"label"; valueRole:"value"
                            currentIndex: Math.max(0,idx(model,dash.appearance.accent,"value"))
                            enabled: !backend.busy
                            onActivated: function(index) {
                                if (!optionAvailable(index)) {
                                    currentIndex = Qt.binding(function() { return Math.max(0,idx(accentPicker.model,dash.appearance.accent,"value")) })
                                    return
                                }
                                backend.setAppearance(dash.appearance.theme,currentValue)
                            }
                        }
                    }
                    Rectangle { width: 40; height: 40; radius: 11; color: win.accent; border.color: win.inputBorder; Layout.alignment: Qt.AlignBottom }
                }
                Small { text: "Puedes dejar que Estudio adapte tanto el tema como el color de acento al cielo, o fijarlos manualmente."; Layout.fillWidth: true }
                Small {
                    objectName: "systemAccentNotice"
                    visible: !win.theme.systemAccentAvailable
                    text: "No se puede obtener el color de acento de tu sistema." + (dash.appearance.accent === "system" ? " Se utiliza temporalmente el acento según el cielo." : "")
                    Layout.fillWidth: true
                }
                Separator {}
                SkyPreferences {
                    id: mainSkyOptions
                    objectName: "mainSkyPreferences"; Layout.fillWidth: true
                    prefs: dash.appearance; colors: win.theme; skyState: dash.sky
                    active: win.visible && win.visibility !== Window.Minimized
                    enabled: !backend.busy
                    onPreferenceChanged: function(key,value) { backend.setSkyPreference(key,value) }
                }
                Separator {}
                Body { text: "Panel de estado lateral"; font.weight: Font.DemiBold }
                JCombo {
                    objectName: "statusPanelPicker"
                    Layout.fillWidth: true
                    model: [{label:"Widget de estado rápido (predeterminado)",value:"quick"},{label:"Panel compacto",value:"compact"}]
                    textRole: "label"; valueRole: "value"
                    currentIndex: win.quickStatusPanel ? 0 : 1
                    enabled: !backend.busy
                    onActivated: backend.setStatusPanel(currentValue)
                }
                Small { text: "El widget completo incluye la próxima clase, información del motor y acciones contextuales. El compacto conserva solo el estado y la acción principal."; Layout.fillWidth: true }

            }
            Card {
                Layout.fillWidth: true
                Section { symbol: "sun"; label: "Cielo de Jornada"; caption: dash.sky.phase }
                Body { text: "Ubicación de referencia"; font.weight: Font.DemiBold }
                RowLayout {
                    Layout.fillWidth: true
                    JCombo { id: skyCity; Layout.fillWidth: true; model: dash.sky.cities; textRole: "label"; valueRole: "value"; currentIndex: Math.max(0,idx(dash.sky.cities,dash.sky.city,"value")); enabled: !backend.busy; onActivated: backend.setSkyCity(currentValue) }
                    Pill { label: dash.sky.place; tint: win.blue }
                }
                JButton { text: "Detectar ubicación por IP"; enabled: !backend.busy; onClicked: ipLocationDialog.open() }
                Small { text: "El cielo se calcula con la posición solar y el instante real, incluido el cambio de hora. Puedes usar una ciudad, tu zona horaria o consultar una ubicación aproximada por IP. No se utiliza GPS."; Layout.fillWidth: true }
            }
            Card {
                id: captureCard
                objectName: "captureSettingsCard"
                pendingChanges: prefs.captureDirty
                Layout.fillWidth: true
                Section { symbol: "mic"; label: "Grabación y transcripción" }
                RowLayout {
                    Layout.fillWidth: true; spacing: 12
                    ColumnLayout { Layout.fillWidth: true; Body { text: "Modelo Whisper" } JCombo { id: voiceModel; model: ["auto","small","medium","large-v3-turbo","large-v3"]; Layout.fillWidth: true; enabled: canEdit && !rec.loading } }
                    ColumnLayout { Layout.fillWidth: true; Body { text: "Dispositivo" } JCombo { id: devicePicker; model: cfg.devices||[]; textRole: "label"; valueRole: "value"; Layout.fillWidth: true; enabled: canEdit && !rec.loading } }
                }
                JCheck { id: saveAudio; text: "Guardar también el archivo de audio"; enabled: canEdit && !rec.loading }
                Separator {}
                JCheck { text: "Solicitar escucha automática al abrir Estudio"; checked: dash.appearance.autoStart; enabled: !backend.busy && (dash.schedule.length>0 || dash.appearance.autoStart); onClicked: {backend.setAutoStart(checked)} }
                Small { text: (dash.schedule.length ? "" : "Añade una franja al horario para habilitar esta opción. ")+"La escucha se activa al abrir Estudio, no al iniciar sesión en Windows o Linux. Fuera de las franjas no guarda clases."; Layout.fillWidth: true }
                Body { text: "Márgenes de grabación automática (minutos)"; font.weight: Font.DemiBold }
                RowLayout {
                    Layout.fillWidth: true; spacing: 12
                    MarginTile { id: startMargin; objectName: "startMargin"; label: "Antes de clase"; enabled: canEdit && !rec.loading }
                    MarginTile { id: breakMargin; objectName: "breakMargin"; label: "Descanso"; enabled: canEdit && !rec.loading }
                    MarginTile { id: endMargin; objectName: "endMargin"; label: "Después de clase"; enabled: canEdit && !rec.loading }
                }
                Small { text: "Los cambios de modelo y dispositivo se aplican al reiniciar Estudio."; Layout.fillWidth: true }
                SaveNotice { id: captureNotice; objectName: "captureSaveNotice"; pending: prefs.captureDirty }
                JButton { objectName: "saveCaptureButton"; text: "Guardar ajustes de grabación"; primary: prefs.captureDirty; enabled: canEdit && !rec.loading && prefs.captureDirty && devicePicker.currentIndex>=0; onClicked: backend.saveRecordingSettings(voiceModel.currentText,devicePicker.currentValue,saveAudio.checked,startMargin.value,breakMargin.value,endMargin.value) }
                AdvancedOptions {
                    objectName: "modelStorageAdvanced"
                    description: "Modelos descargados y almacenamiento"
                    property var storage: cfg.storage || ({})
                    Body { text: "Modelos Faster Whisper (CPU / CUDA)"; font.weight: Font.DemiBold; Layout.fillWidth: true }
                    Small { text: cfg.storage ? (cfg.storage.error || cfg.storage.path || "") : ""; Layout.fillWidth: true }
                    Small { text: cfg.storage && cfg.storage.totalSize ? "Espacio total en esta caché: " + cfg.storage.totalSize : ""; Layout.fillWidth: true }
                    Small { text: "Caché propia de Faster Whisper. La caché global de Hugging Face no se modifica."; Layout.fillWidth: true }
                    Repeater {
                        model: cfg.storage ? (cfg.storage.models || []) : []
                        Rectangle {
                            required property var modelData
                            Layout.fillWidth: true; radius: 9; color: win.surface; implicitHeight: modelRow.implicitHeight+16
                            RowLayout {
                                id: modelRow; anchors.fill: parent; anchors.margins: 8
                                ColumnLayout {
                                    Layout.fillWidth: true; spacing: 3
                                    Body { text: modelData.repo; Layout.fillWidth: true }
                                    Small { text: modelData.size + (modelData.complete ? " · Disponible" : " · Incompleto") + (modelData.protected ? " · Protegido" : ""); Layout.fillWidth: true }
                                }
                                JButton { text: "Eliminar"; danger: true; enabled: win.canEdit && !rec.loading && !modelData.protected; onClicked: { modelDeleteDialog.repo = modelData.repo; modelDeleteDialog.open() } }
                            }
                        }
                    }
                    Small { visible: !cfg.storage || !(cfg.storage.models || []).length; text: "No se han detectado modelos en esta ubicación."; Layout.fillWidth: true }
                    RowLayout {
                        Layout.fillWidth: true
                        JCombo { id: storageModelPicker; model: ["tiny","base","small","medium","large-v3-turbo","large-v3"]; Layout.fillWidth: true; enabled: win.canEdit && !rec.loading }
                        JButton { text: "Descargar"; enabled: win.canEdit && !rec.loading; onClicked: { modelDownloadDialog.name=storageModelPicker.currentText; modelDownloadDialog.open() } }
                    }
                    Small { visible: !!backend.accelerationProgress; text: backend.accelerationProgress; Layout.fillWidth: true }
                    RowLayout {
                        Layout.fillWidth: true
                        JButton { text: "Cambiar ubicación"; enabled: win.canEdit && !rec.loading; onClicked: backend.chooseModelStorage() }
                        JButton { text: "Predeterminada"; enabled: win.canEdit && !rec.loading && !!(cfg.storage && cfg.storage.parent); onClicked: backend.resetModelStorage() }
                        JButton { text: "Actualizar"; enabled: !backend.busy; onClicked: backend.refreshModelStorage() }
                    }
                    JButton { text: "Limpiar descargas incompletas"; enabled: win.canEdit && !rec.loading; onClicked: modelCleanupDialog.open() }
                    RowLayout {
                        Layout.fillWidth: true
                        JButton { text: "Importar modelos existentes"; enabled: win.canEdit && !rec.loading; onClicked: modelImportDialog.open() }
                        JButton { text: "Copiar y cambiar ubicación"; enabled: win.canEdit && !rec.loading; onClicked: modelMigrationDialog.open() }
                    }
                    JButton { text: "Limpiar archivos compartidos huérfanos"; enabled: win.canEdit && !rec.loading; onClicked: blobCleanupDialog.open() }
                    Small { text: "Cambiar de ubicación conserva los archivos anteriores. La copia importa modelos completos compatibles sin sobrescribir. Reinicia Estudio para utilizar la nueva carpeta."; Layout.fillWidth: true }
                    Separator {}
                    Body { text: "Modelos Vulkan y OpenVINO"; font.weight: Font.DemiBold }
                    Small { text: "Los motores, bibliotecas y modelos manuales se conservan. Cambia a CPU y reinicia para liberar un modelo protegido."; Layout.fillWidth: true }
                    Small { visible: !!(cfg.storage && cfg.storage.acceleratorError); text: cfg.storage ? cfg.storage.acceleratorError || "" : ""; Layout.fillWidth: true }
                    Repeater {
                        model: cfg.storage ? (cfg.storage.accelerators || []) : []
                        RowLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 3
                                Body { text: modelData.engine + " · " + modelData.name; Layout.fillWidth: true }
                                Small { text: modelData.size + (modelData.complete ? " · Disponible" : " · Incompleto") + (modelData.protected ? " · Protegido" : ""); Layout.fillWidth: true }
                            }
                            JButton { text: "Eliminar"; danger: true; enabled: win.canEdit && !rec.loading && !modelData.protected; onClicked: { acceleratorDeleteDialog.modelId = modelData.id; acceleratorDeleteDialog.modelName = modelData.name; acceleratorDeleteDialog.open() } }
                        }
                    }
                    Small { visible: !cfg.storage || !(cfg.storage.accelerators || []).length; text: "No se han detectado modelos de aceleración administrados."; Layout.fillWidth: true }
                }
            }
            Card {
                id: accelerationCard
                objectName: "accelerationCard"
                Layout.fillWidth: true
                property var hardware: cfg.hardware || ({})
                property var nvidia: accelerationCard.hardware.nvidia || ({})
                property var intel: accelerationCard.hardware.intel || ({})
                property var vulkan: accelerationCard.hardware.vulkan || ({})
                property var vendors: accelerationCard.hardware.vendors || []
                Section { symbol: "cpu"; label: "Aceleración de hardware" }
                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        Layout.fillWidth: true
                        Body { text: "Modelo y dispositivo en uso"; font.weight: Font.DemiBold }
                        Small { text: rec.loading ? win.preparationLabel : rec.modelReady ? rec.modelDescription || "Modelo preparado" : "Modelo no disponible"; Layout.fillWidth: true }
                    }
                    JButton { text: "Comprobar hardware"; enabled: !backend.busy; onClicked: backend.refreshAcceleration() }
                }
                Small { text: accelerationCard.hardware.error || (accelerationCard.vendors.length ? "GPU detectadas: " + accelerationCard.vendors.map(function(v) { return v === "amd" ? "AMD" : v === "intel" ? "Intel" : "NVIDIA" }).join(" · ") : "No se han detectado GPU NVIDIA, Intel o AMD. Puedes utilizar la CPU."); Layout.fillWidth: true }
                Small { text: "Automático utiliza CUDA si sus bibliotecas están disponibles, después OpenVINO si está preparado y, en caso contrario, CPU. Vulkan se selecciona explícitamente. Instalar recursos no cambia tus ajustes. La compatibilidad real depende del controlador y de la memoria disponible."; Layout.fillWidth: true }
                Separator {}
                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        Layout.fillWidth: true
                        Body { text: "NVIDIA · CUDA 12 / cuDNN 9"; font.weight: Font.DemiBold }
                        Small { text: accelerationCard.nvidia.detected ? accelerationCard.nvidia.text || "" : "No se ha detectado una GPU NVIDIA."; Layout.fillWidth: true }
                    }
                    JButton { objectName: "installNvidiaButton"; text: "Instalar aceleración NVIDIA"; enabled: canEdit && !rec.loading && !!accelerationCard.nvidia.canInstall; onClicked: cudaDialog.open() }
                }
                Separator {}
                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        Layout.fillWidth: true
                        Body { text: "Intel · OpenVINO"; font.weight: Font.DemiBold }
                        Small { text: accelerationCard.intel.detected ? accelerationCard.intel.text || "" : "No se ha detectado una GPU Intel."; Layout.fillWidth: true }
                    }
                    JButton { objectName: "installIntelButton"; text: "Instalar aceleración Intel"; enabled: canEdit && !rec.loading && !!accelerationCard.intel.canInstall; onClicked: accelerationDialog.open() }
                }
                Separator {}
                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        Layout.fillWidth: true
                        Body { text: "AMD / Intel · Vulkan"; font.weight: Font.DemiBold }
                        Small { text: "GPU integradas y dedicadas · Experimental · Requiere Vulkan 1.2 o superior."; Layout.fillWidth: true }
                        Small { text: accelerationCard.vulkan.detected ? accelerationCard.vulkan.text || "" : "No se ha detectado una GPU AMD o Intel."; Layout.fillWidth: true }
                    }
                    JButton { objectName: "installVulkanButton"; text: "Preparar aceleración Vulkan"; enabled: canEdit && !rec.loading && !!accelerationCard.vulkan.canInstall; onClicked: vulkanDialog.open() }
                }
                Small { visible: backend.accelerationProgress !== ""; text: backend.accelerationProgress; Layout.fillWidth: true }
            }
            Card {
                id: providerCard
                objectName: "providerSettingsCard"
                pendingChanges: prefs.providerDirty || prefs.hubDirty
                Layout.fillWidth: true
                Section { symbol: "doc"; label: "Resúmenes e inteligencia artificial"; caption: cfg.localSummaries?"Configurado":"Sin resúmenes locales" }
                AutoSummaryControl {}
                Separator {}
                Body { text: "Proveedor" }
                JCombo { id: providerPicker; Layout.fillWidth: true; model: prefs.options; textRole: "label"; enabled: canEdit && !win.summaryRunning; onActivated: {providerModel.text=prefs.selectedModel();apiKey.text=""} }
                Small { text: "El audio permanece en tu ordenador. Para generar resúmenes, se envía la transcripción al proveedor elegido."; Layout.fillWidth: true }
                Rectangle {
                    visible: prefs.chosen.provider==="chatgpt"; Layout.fillWidth: true; implicitHeight: chatBox.implicitHeight+24; color: win.paper; radius: 12
                    ColumnLayout {
                        id: chatBox; anchors.fill: parent; anchors.margins: 12; spacing: 9
                        RowLayout {
                            Body { text: "Cuenta de ChatGPT"; font.weight: Font.Bold; Layout.fillWidth: true }
                            Pill { label: cfg.chat&&cfg.chat.connected?"Conectada":"No conectada"; tint: cfg.chat&&cfg.chat.connected?"#16834D":"#54657B" }
                        }
                        JCombo { id: accounts; Layout.fillWidth: true; model: cfg.chat?cfg.chat.accounts:[]; textRole: "label"; valueRole: "id"; currentIndex: cfg.chat?idx(cfg.chat.accounts,cfg.chat.active,"id"):-1; enabled: canEdit && !backend.summarizing; onActivated: backend.chatAction("select",currentValue) }
                        RowLayout {
                            Layout.fillWidth: true
                            JButton { text: "Conectar cuenta"; enabled: canEdit && !backend.summarizing; onClicked: backend.chatAction("connect","") }
                            JButton { text: "Reautorizar"; enabled: canEdit && !backend.summarizing && !!(cfg.chat&&cfg.chat.active); onClicked: backend.chatAction("connect",cfg.chat.active) }
                            JButton { text: "Desconectar"; danger: true; enabled: canEdit && !backend.summarizing && !!(cfg.chat&&cfg.chat.active); onClicked: disconnectDialog.open() }
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            JCombo { id: chatModels; enabled: canEdit && !win.summaryRunning; Layout.fillWidth: true; model: cfg.chatModels||[]; textRole: "name"; valueRole: "id"; currentIndex: idx(cfg.chatModels||[],providerModel.text,"id"); onActivated: providerModel.text=currentValue }
                            JButton { text: "Consultar modelos"; enabled: canEdit && !!(cfg.chat&&cfg.chat.connected); onClicked: backend.chatAction("models","") }
                        }
                        JButton { text: "Reanudar uso"; visible: !!(cfg.chat&&cfg.chat.paused); enabled: canEdit; onClicked: backend.chatAction("resume","") }
                        Small { text: "La autorización se realiza en tu navegador. No se muestran ni se copian tokens en la interfaz."; Layout.fillWidth: true }
                    }
                }
                Body { text: "Modelo"; visible: prefs.chosen.provider!=="claude" || prefs.chosen.mode==="api" }
                JField { id: providerModel; enabled: canEdit && !win.summaryRunning; visible: prefs.chosen.provider!=="claude" || prefs.chosen.mode==="api"; placeholderText: "Identificador del modelo"; Layout.fillWidth: true }
                Body { text: "URL base"; visible: prefs.chosen.provider==="openai" }
                JField { id: endpoint; enabled: canEdit && !win.summaryRunning; visible: prefs.chosen.provider==="openai"; placeholderText: "https://…/v1"; Layout.fillWidth: true }
                Body { text: "Clave API (opcional si ya está guardada)"; visible: prefs.chosen.mode==="api" }
                JField { id: apiKey; enabled: canEdit && !win.summaryRunning; echoMode: TextInput.Password; visible: prefs.chosen.mode==="api"; placeholderText: "Dejar vacío para conservar la clave"; Layout.fillWidth: true }
                SaveNotice { id: providerNotice; objectName: "providerSaveNotice"; pending: prefs.providerDirty }
                JButton { objectName: "saveProviderButton"; text: "Guardar ajustes de proveedor"; primary: prefs.providerDirty; enabled: canEdit && !win.summaryRunning && prefs.providerDirty; onClicked: backend.saveProvider(prefs.chosen.provider,prefs.chosen.mode,providerModel.text,endpoint.text,apiKey.text) }
                Separator {}
                AdvancedOptions {
                    objectName: "aiAdvancedOptions"
                    description: "Integraciones externas y Claude Desktop" + (prefs.hubDirty ? " · Cambios sin guardar" : "")
                    DesktopSwitch {
                        objectName: "mcpIntegrationSwitch"
                        text: "Integración MCP con Claude Desktop"
                        preference: "mcp"
                        checked: !!(cfg.mcp && cfg.mcp.registered)
                        enabled: win.canEdit && !!(cfg.mcp && !cfg.mcp.isolated && !cfg.mcp.invalid && (cfg.mcp.available || cfg.mcp.registered))
                    }
                    Small { Layout.fillWidth: true; text: cfg.mcp && cfg.mcp.isolated ? "No disponible en instancias aisladas." : cfg.mcp && cfg.mcp.invalid ? "Configuración de Claude no válida. No se modificará." : cfg.mcp && !cfg.mcp.available ? "Claude Desktop no detectado." : "Permite consultar los recursos de Estudio desde Claude Desktop. No es necesario para los resúmenes. Reinicia Claude tras cambiarlo." }
                    Body { text: "Panel externo de Claude (opcional)"; font.weight: Font.DemiBold }
                    RowLayout {
                        JField { id: hubUrl; placeholderText: "https://…"; Layout.fillWidth: true; enabled: canEdit }
                        JButton { objectName: "saveHubButton"; text: "Guardar enlace"; primary: prefs.hubDirty; enabled: canEdit && prefs.hubDirty; onClicked: backend.saveHubUrl(hubUrl.text) }
                        JButton { text: "Abrir"; enabled: !!cfg.hubUrl; onClicked: Qt.openUrlExternally(cfg.hubUrl) }
                    }
                    SaveNotice { id: hubNotice; objectName: "hubSaveNotice"; pending: prefs.hubDirty }
                }
            }
            Card {
                id: appCard
                Layout.fillWidth: true
                Section { symbol: "settings"; label: "Aplicación"; caption: "Qt Quick" }
                Body { text: "Al cerrar la ventana"; font.weight: Font.DemiBold }
                JCombo {
                    objectName: "closeBehaviorPicker"
                    Layout.fillWidth: true; textRole: "label"; valueRole: "value"
                    model: [{label:"Minimizar a la bandeja",value:"tray"},{label:"Minimizar a la barra de tareas",value:"minimize"},{label:"Salir de Estudio",value:"exit"},{label:"Preguntar cada vez",value:"ask"}]
                    disabledIndexes: win.desktopPrefs.trayAvailable ? [] : [0]
                    currentIndex: win.idx(model, win.desktopPrefs.close, "value")
                    enabled: !backend.busy
                    onActivated: backend.setDesktopPreference("close", currentValue)
                }
                Small { Layout.fillWidth: true; text: win.desktopPrefs.trayAvailable ? "Minimizar mantiene Estudio activo. Salir detiene la escucha y espera a la transcripción pendiente." : "Tu escritorio no ofrece bandeja. Si está seleccionada, Estudio se minimiza a la barra de tareas." }
                Separator {}
                DesktopSwitch { preference: "login"; text: "Iniciar Estudio al iniciar sesión"; checked: !!win.desktopPrefs.loginEnabled; enabled: !backend.busy && !!win.desktopPrefs.loginSupported }
                Small { Layout.fillWidth: true; text: "El inicio con el sistema es independiente de la escucha automática. No concede permiso para grabar." }
                Body { text: "Al iniciar con el sistema"; font.weight: Font.DemiBold }
                JCombo {
                    objectName: "startupBehaviorPicker"
                    Layout.fillWidth: true; textRole: "label"; valueRole: "value"
                    model: [{label:"Mostrar ventana",value:"window"},{label:"Iniciar en la bandeja",value:"tray"},{label:"Minimizado en la barra de tareas",value:"minimize"}]
                    disabledIndexes: win.desktopPrefs.trayAvailable ? [] : [1]
                    currentIndex: win.idx(model, win.desktopPrefs.startup, "value")
                    enabled: !backend.busy && !!win.desktopPrefs.loginEnabled
                    onActivated: backend.setDesktopPreference("startup", currentValue)
                }
                Small { Layout.fillWidth: true; visible: !win.desktopPrefs.loginSupported; text: win.desktopPrefs.loginIsolated ? "No disponible en instancias aisladas de desarrollo: evita crear registros de inicio de prueba." : "No se puede configurar el inicio automático en este sistema." }
                AdvancedOptions {
                    objectName: "systemAdvancedOptions"
                    description: "Mantenimiento de registros de inicio y almacenamiento"
                    Small { text: "Retira las entradas de inicio de pruebas anteriores de Estudio. No afecta al inicio de la instalación principal."; Layout.fillWidth: true }
                    JButton { text: "Limpiar entradas de prueba"; enabled: !backend.busy && !!cfg.mcp && !cfg.mcp.isolated; onClicked: startupCleanupDialog.open() }
                    Separator {}
                    Small { text: "Consulta el espacio ocupado por los datos y las cachés de esta instalación. No incluye la caché global ni ubicaciones antiguas externas."; Layout.fillWidth: true }
                    JButton { text: "Consultar almacenamiento"; enabled: !backend.busy; onClicked: { storageOverviewDialog.loading = true; storageOverviewDialog.dismissed = false; storageOverviewDialog.overview = ({}); storageOverviewDialog.open(); backend.inspectStorage() } }
                }
                Separator {}
                RowLayout {
                    JButton { text: "Abrir asistente de configuración"; enabled: win.canEdit && !rec.loading; onClicked: backend.requestSetup() }
                    JButton { text: "Buscar actualizaciones"; enabled: !backend.busy; onClicked: backend.checkUpdates() }
                    JButton { text: "GitHub"; symbol: "github"; onClicked: Qt.openUrlExternally("https://github.com/ganxxhy/class-transcripter") }
                    JButton { text: "Salir de Estudio"; danger: true; onClicked: quitDialog.open() }
                }
            }
            Card {
                Layout.fillWidth: true
                Section { symbol: "settings"; label: "Actualizaciones" }
                DesktopSwitch { preference: "checkUpdates"; text: "Comprobar actualizaciones automáticamente"; checked: !!win.desktopPrefs.checkUpdates; enabled: !backend.busy }
                Small { Layout.fillWidth: true; text: "Al iniciar y cada seis horas. Las builds de prueba no se actualizan." }
                DesktopSwitch { preference: "update"; text: "Notificar nuevas versiones"; checked: !!win.desktopPrefs.categories.update; enabled: !backend.busy && !!win.desktopPrefs.notifications }
                DesktopSwitch { preference: "downloadUpdates"; text: "Descargar actualizaciones automáticamente"; checked: !!win.desktopPrefs.downloadUpdates; enabled: !backend.busy && !!win.desktopPrefs.checkUpdates }
                Small { Layout.fillWidth: true; text: "La instalación requiere confirmación y que Estudio no tenga trabajos pendientes." }
                Small { Layout.fillWidth: true; visible: !!win.desktopPrefs.updateStatus; text: win.desktopPrefs.updateStatus || "" }
                JButton { text: "Buscar / instalar actualización"; enabled: !backend.busy; onClicked: backend.checkUpdates() }
                AdvancedOptions {
                    objectName: "updateStorageAdvanced"
                    description: "Caché de instaladores y actualizaciones"
                    Small { text: cfg.updateStorage ? (cfg.updateStorage.error || (cfg.updateStorage.count ? win.countLabel(cfg.updateStorage.count, "archivo", "archivos") + " · " + cfg.updateStorage.size : "No hay instaladores en caché")) : "Sin datos"; Layout.fillWidth: true }
                    JButton { text: "Limpiar caché de actualizaciones"; enabled: !backend.busy && !!(cfg.updateStorage && cfg.updateStorage.count); onClicked: updateCleanupDialog.open() }
                    Small { text: "Los instaladores volverán a descargarse cuando sea necesario. No se eliminan clases ni ajustes."; Layout.fillWidth: true }
                }
            }
            Card {
                id: notificationCard
                Layout.fillWidth: true
                Section { symbol: "settings"; label: "Notificaciones" }
                DesktopSwitch { preference: "notifications"; text: "Activar notificaciones del sistema"; checked: !!win.desktopPrefs.notifications; enabled: !backend.busy }
                Small { Layout.fillWidth: true; text: !win.desktopPrefs.notificationChecked ? "La disponibilidad depende del servicio de notificaciones del escritorio." : win.desktopPrefs.notificationAvailable ? "Servicio de notificaciones disponible." : "No se ha podido contactar con el servicio de notificaciones. Los avisos internos y el registro siguen disponibles." }
                Repeater {
                    model: [{key:"recording",label:"Inicio y fin de grabación"},{key:"transcription",label:"Transcripciones completadas"},{key:"summary",label:"Resúmenes disponibles"},{key:"upcoming",label:"Próximas clases (5 minutos antes)"},{key:"error",label:"Errores importantes"},{key:"warning",label:"Advertencias técnicas"}]
                    DesktopSwitch {
                        required property var modelData
                        preference: modelData.key; text: modelData.label
                        checked: !!win.desktopPrefs.categories[modelData.key]
                        enabled: !backend.busy && !!win.desktopPrefs.notifications
                    }
                }
                Separator {}
                DesktopSwitch { preference: "backgroundOnly"; text: "Notificar solo en segundo plano"; checked: !!win.desktopPrefs.backgroundOnly; enabled: !backend.busy && !!win.desktopPrefs.notifications }
                Small { Layout.fillWidth: true; text: "Los avisos no incluyen nombres de asignaturas ni contenido de clases. El sistema puede silenciar las notificaciones según sus preferencias." }
            }
        }
    }

    Component {
        id: logPage
        Pages.LogPage {
            windowContext: win; headingFont: displayFont; pageBackend: backend; buttonFont: uiFont; logFont: monoFont
            onReportRequested: function(title, body) { issueTitle.text=title; issueBody.text=body; reportDialog.open() }
        }
    }

    JDialog {
        id: reportDialog
        objectName: "reportIssueDialog"
        title: "Preparar incidencia en GitHub"
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(650,win.width-40)
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: ColumnLayout {
            spacing: 10
            Body { text: "Revisa y modifica el texto antes de abrir GitHub. Se ha intentado ocultar información privada, pero comprueba el mensaje. No se publicará nada automáticamente."; Layout.fillWidth: true }
            JField { id: issueTitle; objectName: "issueTitleField"; Layout.fillWidth: true; maximumLength: 180 }
            ScrollView { Layout.fillWidth: true; Layout.preferredHeight: 290; JArea { id: issueBody; objectName: "issueBodyField"; textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap; font.family: monoFont } }
        }
        onOpened: { var ok=standardButton(Dialog.Ok); if(ok)ok.text="Abrir GitHub" }
        onAccepted: backend.openIssue(issueTitle.text,issueBody.text)
    }

    PermissionDialog {
        id: recordingPermission
        objectName: "recordingPermission"
        property string kind: "manual"
        property string subjectId: ""
        property string newName: ""
        property string newColor: ""
        title: "Permiso para grabar"
        modal: true; anchors.centerIn: Overlay.overlay
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: ColumnLayout {
            spacing: 8
            Body { text: "Antes de grabar, asegúrate de tener permiso del profesorado y de cumplir las normas de tu universidad. Solo tú puedes confirmar que estás autorizado a grabar esta clase."; Layout.fillWidth: true }
            Small { text: recordingPermission.kind === "change" ? "Si no tienes permiso para la nueva clase, pulsa Cancelar. No se cambiará la asignatura actual." : "Si no tienes permiso, pulsa Cancelar. El micrófono no se iniciará."; Layout.fillWidth: true }
        }
        onOpened: { var ok=standardButton(Dialog.Ok); if(ok)ok.text="Aceptar" }
        onAccepted: {
            if (kind === "change") { if (rec.active) backend.changeSubject(subjectId) }
            else if (win.canStart) {
                if (kind === "create") backend.createSubjectAndRecord(newName,newColor)
                else backend.startRecording(subjectId)
            }
        }
    }
    JDialog {
        id: modeDialog
        objectName: "modeDialog"
        property bool changing: false
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(440,win.width-40)
        title: changing?"Cambiar asignatura":"Iniciar grabación"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: ColumnLayout {
            spacing: 12
            Body { text: modeDialog.changing ? (rec.mode==="auto" ? "Cambiarás a grabación manual. Se cerrará la clase anterior si existe." : "Selecciona la asignatura de la nueva clase.") : "Elige la asignatura que vas a grabar ahora. No necesitas un horario."; Layout.fillWidth: true }
            JCombo { id: recordSubject; Layout.fillWidth: true; model: dash.subjects; textRole:"name"; valueRole:"id"; onCurrentIndexChanged: { if(modeDialog.opened) { var ok=modeDialog.standardButton(Dialog.Ok); if(ok)ok.enabled=currentIndex>=0 && (modeDialog.changing || win.canStart) } } }
            Small { text: "Después de elegir la asignatura, tendrás que confirmar que tienes permiso para grabarla."; Layout.fillWidth: true }
            JButton { text: "Seguir mi horario en automático"; visible: !modeDialog.changing && dash.schedule.length>0; Layout.fillWidth: true; onClicked: { modeDialog.close(); autoDialog.open() } }
        }
        onOpened: { var ok=standardButton(Dialog.Ok); if(ok) {ok.text="Continuar";ok.enabled=recordSubject.currentIndex>=0 && (changing || win.canStart)} }
        onAccepted: {
            if(recordSubject.currentValue && (changing || win.canStart)) {
                recordingPermission.kind=changing ? "change" : "manual"
                recordingPermission.subjectId=recordSubject.currentValue
                Qt.callLater(function() { recordingPermission.open() })
            }
        }
    }
    PermissionDialog {
        id: autoDialog
        objectName: "autoPermission"
        title: "Permiso para grabar automáticamente"; modal: true; anchors.centerIn: Overlay.overlay
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Antes de activar la escucha, asegúrate de tener permiso del profesorado para grabar las clases de tu horario y cumplir las normas de tu universidad. Estudio mantendrá el micrófono activo y guardará las clases programadas, incluidos los márgenes. Si no tienes permiso, pulsa Cancelar." }
        onOpened: { var ok=standardButton(Dialog.Ok); if(ok)ok.text="Aceptar" }
        onAccepted: { if(win.canStart) backend.startRecording("") }
    }
    JDialog {
        id: stopDialog
        title: win.waitingSchedule ? "Desactivar escucha automática" : "Detener escucha"
        modal: true; anchors.centerIn: Overlay.overlay; width: 420; standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Se detendrá el micrófono. Estudio terminará de procesar los fragmentos de audio pendientes." }
        onOpened: { var ok=standardButton(Dialog.Ok); if(ok)ok.text="Detener" }
        onAccepted: backend.stopRecording()
    }
    JDialog {
        id: subjectEdit
        objectName: "subjectEdit"
        property string sid: ""
        property bool startAfter: false
        property string chosenColor: "#2563EB"
        modal: true; anchors.centerIn: Overlay.overlay; width: 420; title: startAfter ? "Crea una asignatura y graba" : sid?"Editar asignatura":"Nueva asignatura"
        standardButtons: Dialog.Save | Dialog.Cancel
        contentItem: ColumnLayout {
            spacing: 12
            Small { visible: subjectEdit.startAfter; Layout.fillWidth: true; text: "No necesitas configurar el horario. Después tendrás que confirmar que tienes permiso para grabar." }
            Body { text: "Nombre" }
            JField { id: subjectName; Layout.fillWidth: true; placeholderText: "Ej. Programación avanzada"; maximumLength: 120; onTextChanged: {var save=subjectEdit.standardButton(Dialog.Save); if(save)save.enabled=text.trim().length>0} }
            Body { text: "Color" }
            Flow {
                Layout.fillWidth: true; spacing: 8
                Repeater {
                    model: win.colors
                    Button {
                        id: colorChoice; required property string modelData; width:32; height:32; text:""; Accessible.name: "Color "+modelData
                        background: Rectangle {radius: 16;color: colorChoice.modelData;border.color: subjectEdit.chosenColor===colorChoice.modelData?win.ink:"transparent";border.width:3}
                        onClicked: subjectEdit.chosenColor=modelData
                    }
                }
            }
        }
        onOpened: { var save=standardButton(Dialog.Save); if(save) {save.text=startAfter ? "Continuar" : "Guardar";save.enabled=subjectName.text.trim().length>0} subjectName.forceActiveFocus() }
        onAccepted: {
            if(startAfter) {
                if(win.canStart) {
                    recordingPermission.kind="create"
                    recordingPermission.newName=subjectName.text
                    recordingPermission.newColor=chosenColor
                    Qt.callLater(function() { recordingPermission.open() })
                }
            } else backend.saveSubject(sid,subjectName.text,chosenColor)
        }
    }
    JDialog {
        id: scheduleEdit
        objectName: "scheduleEditDialog"
        property int slotIndex: -1
        modal: true; anchors.centerIn: Overlay.overlay; width: 420; title: slotIndex<0?"Añadir clase al horario":"Editar franja"
        standardButtons: Dialog.Save | Dialog.Cancel
        contentItem: ColumnLayout {
            spacing: 10
            Body { text: "Día" }
            JCombo { id: slotDay; model:win.dayNames; Layout.fillWidth:true }
            Body { text: "Asignatura" }
            JCombo { id: slotSubject; model:dash.subjects; textRole:"name";valueRole:"id"; Layout.fillWidth:true }
            RowLayout {
                Layout.fillWidth: true
                ColumnLayout { Layout.fillWidth:true; Body {text:"Inicio"} JField {id:slotStart; Layout.fillWidth:true; placeholderText:"09:00"; maximumLength:5} }
                ColumnLayout { Layout.fillWidth:true; Body {text:"Fin"} JField {id:slotEnd; Layout.fillWidth:true; placeholderText:"10:00"; maximumLength:5} }
            }
            Body { text: "Aula (opcional)" }
            JField { id: slotRoom; Layout.fillWidth:true; maximumLength:120 }
        }
        onAccepted: backend.saveSlot(slotIndex,win.dayKeys[slotDay.currentIndex],slotStart.text,slotEnd.text,slotSubject.currentValue||"",slotRoom.text)
    }
    JDialog {
        id: releaseNotesDialog
        property string releaseVersion: ""
        property string notes: ""
        title: "Novedades de Estudio " + releaseVersion
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(640,win.width-40)
        standardButtons: Dialog.Ok
        contentItem: ScrollView {
            implicitHeight: 300
            JArea { text: releaseNotesDialog.notes; textFormat: TextEdit.PlainText; readOnly: true; wrapMode: TextEdit.Wrap }
        }
    }
    JDialog {
        id: updateOfferDialog
        property string availableVersion: ""
        title: "Actualización disponible"
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(640,win.width-40)
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: ColumnLayout {
            Body { text: "Estudio " + updateOfferDialog.availableVersion + " está disponible. Si aceptas, Estudio cerrará la sesión actual y abrirá el asistente nativo de actualización. Tus clases y ajustes se conservarán."; Layout.fillWidth: true }
            Small { text: "Termina cualquier grabación, transcripción o resumen antes de actualizar."; Layout.fillWidth: true }
        }
        onAccepted: backend.requestUpdate()
    }
    JDialog {
        id: importDialog
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(650,win.width-40); title: "Importar horario"
        standardButtons: Dialog.Save | Dialog.Cancel
        contentItem: ColumnLayout {
            spacing: 10
            Body { text: "Pega el JSON del horario. Puedes copiar el prompt y pedir a Claude o ChatGPT que lea una captura. Se añadirán únicamente las franjas nuevas; si hay solapamientos, no se guardará nada."; Layout.fillWidth:true }
            RowLayout {
                JButton {text:"Copiar prompt";onClicked:backend.copyText("Lee mi horario y devuelve SOLO JSON: {\"asignaturas\":[{\"id\":\"id\",\"nombre\":\"Nombre\"}],\"horario\":[{\"dia\":\"lunes\",\"inicio\":\"09:00\",\"fin\":\"10:00\",\"asignatura\":\"id\",\"aula\":\"\"}]}. Una franja por clase, días lunes a domingo, horas HH:MM.")}
                JButton {text:"ChatGPT";onClicked:Qt.openUrlExternally("https://chatgpt.com/")}
                JButton {text:"Claude";onClicked:Qt.openUrlExternally("https://claude.ai/")}
            }
            ScrollView {Layout.fillWidth:true;Layout.preferredHeight:220; JArea {id:importText;wrapMode:TextEdit.Wrap;font.family:monoFont;placeholderText:"Pega aquí el JSON…"} }
        }
        onAccepted: backend.importSchedule(importText.text)
    }
    JDialog {
        id: modelImportDialog
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(500,win.width-40); title: "Importar modelos existentes"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Selecciona una carpeta hub de Hugging Face de confianza. Se copiarán los modelos compatibles completos sin modificar el origen. No se verifica su procedencia ni se sobrescriben modelos existentes." }
        onAccepted: backend.importStoredModels()
    }
    JDialog {
        id: modelMigrationDialog
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(500,win.width-40); title: "Copiar modelos y cambiar ubicación"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Se copiarán los modelos compatibles completos a la nueva ubicación. Puede requerir varios GB. Los originales no se borran. Reinicia Estudio tras completar la operación." }
        onAccepted: backend.migrateModelStorage()
    }
    JDialog {
        id: blobCleanupDialog
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(460,win.width-40); title: "Limpiar archivos huérfanos"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Solo se eliminarán archivos compartidos de la caché privada sin referencias vivas reconocidas. No se eliminan revisiones ni la caché global." }
        onAccepted: backend.pruneStoredBlobs()
    }
    JDialog {
        id: acceleratorDeleteDialog
        property string modelId: ""
        property string modelName: ""
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(460,win.width-40); title: "Eliminar modelo de aceleración"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Eliminar " + acceleratorDeleteDialog.modelName + ". El motor y sus bibliotecas se conservan." }
        onAccepted: backend.removeAcceleratorModel(modelId)
    }
    JDialog {
        id: updateCleanupDialog
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(460,win.width-40); title: "Limpiar caché de actualizaciones"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Eliminar los instaladores y descargas parciales administrados por Estudio. Se volverán a descargar si son necesarios." }
        onAccepted: backend.cleanUpdateStorage()
    }
    JDialog {
        id: storageOverviewDialog
        objectName: "storageOverviewDialog"
        property var overview: ({})
        property bool loading: false
        property bool dismissed: false
        onClosed: if (loading) dismissed = true
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(550,win.width-40); title: "Almacenamiento de Estudio"
        standardButtons: Dialog.Close
        contentItem: ColumnLayout {
            spacing: 8
            SkeletonBlock { objectName: "storageSkeleton"; visible: storageOverviewDialog.loading; lines: 4 }
            Body { visible: !storageOverviewDialog.loading; text: "Total de datos y cachés: " + (storageOverviewDialog.overview.totalSize || ""); Layout.fillWidth: true }
            Small { visible: !storageOverviewDialog.loading; text: storageOverviewDialog.overview.path || ""; Layout.fillWidth: true }
            Repeater {
                model: storageOverviewDialog.overview.categories || []
                Small { required property var modelData; text: modelData.name + " · " + modelData.size; Layout.fillWidth: true }
            }
            Small { text: "Total lógico de archivos accesibles. No incluye el tamaño del programa instalado ni ubicaciones externas anteriores."; Layout.fillWidth: true }
        }
    }
    JDialog {
        id: modelCleanupDialog
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(460,win.width-40); title: "Limpiar descargas incompletas"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Se eliminarán los archivos de descargas interrumpidas de la caché propia. No se eliminarán modelos completos." }
        onAccepted: backend.cleanIncompleteModels()
    }
    JDialog {
        id: modelDeleteDialog
        property string repo: ""
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(460,win.width-40); title: "Eliminar modelo"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Eliminar " + modelDeleteDialog.repo + " de la caché propia de Estudio. Podrás descargarlo de nuevo." }
        onAccepted: backend.removeStoredModel(repo)
    }
    JDialog {
        id: modelDownloadDialog
        property string name: ""
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(460,win.width-40); title: "Descargar modelo"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Descargar " + modelDownloadDialog.name + " en la caché propia de Estudio. Puede requerir varios GB de espacio y tráfico de Internet." }
        onAccepted: backend.downloadStoredModel(name)
    }
    JDialog {
        id: startupCleanupDialog
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(460,win.width-40); title: "Limpiar entradas de prueba"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Se retirarán las entradas de arranque de instancias aisladas de Estudio registradas por versiones anteriores. No se borrarán los datos ni el inicio principal." }
        onAccepted: backend.cleanTestStartups()
    }
    JDialog {
        id: confirmDelete
        property string kind: "class"
        property string itemId: ""
        property int slotIndex: -1
        modal: true; anchors.centerIn: Overlay.overlay; width: 420; title: "Confirmar eliminación"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: confirmDelete.kind==="class"?"Se eliminará esta clase y su transcripción y resumen. Esta acción no se puede deshacer.":confirmDelete.kind==="subject"?"Se eliminará la asignatura si no tiene clases ni franjas asociadas.":"Se eliminará la franja del horario."; Layout.fillWidth:true }
        onAccepted: {if(kind==="class")backend.deleteClass(itemId);else if(kind==="subject"){backend.removeSubject(itemId);if(subjectFilter===itemId)subjectFilter=""}else backend.removeSlot(slotIndex)}
    }
    JDialog {
        id: moveDialog
        property string classId: ""
        modal:true; anchors.centerIn:Overlay.overlay; width:400; title:"Mover clase"
        standardButtons: Dialog.Save | Dialog.Cancel
        contentItem: JCombo {id:movePicker; model:dash.subjects; textRole:"name"; valueRole:"id"}
        onAccepted: backend.moveClass(classId,movePicker.currentValue||"")
    }
    JDialog {
        id: regenerate
        modal:true; anchors.centerIn:Overlay.overlay; width:400; title:"Regenerar resumen"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body {text:"Se enviará la transcripción al proveedor configurado y se sustituirá el resumen al finalizar. Puede consumir cuota de tu plan o API."}
        onAccepted: backend.generateSummary(detail.id)
    }
    JDialog {
        id: cudaDialog
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(560,win.width-40); title: "Aceleración NVIDIA"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Estudio descargará bibliotecas oficiales CUDA 12 y cuDNN 9 de NVIDIA (aprox. 1,4 GB; requiere varios GB libres). Se instalarán solo en los datos de Estudio. Es necesario un controlador NVIDIA compatible; no se instalarán controladores ni un toolkit global. Reinicia Estudio al terminar. ¿Continuar?" }
        onAccepted: backend.installCuda()
    }
    JDialog {
        id: accelerationDialog
        modal:true; anchors.centerIn:Overlay.overlay; width:420; title:"Aceleración Intel"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body {text:"Se comprobará la compatibilidad y, si procede, se descargará el paquete OpenVINO y su modelo (puede ocupar varios GB). ¿Continuar?"}
        onAccepted: backend.installAcceleration()
    }
    JDialog {
        id: vulkanDialog
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(560,win.width-40); title: "Aceleración Vulkan (AMD / Intel)"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Se descargarán los modelos GGML de Whisper y detección de voz necesarios (" + (cfg.hardware && cfg.hardware.vulkan ? cfg.hardware.vulkan.downloadLabel || "hasta 3,10 GB" : "hasta 3,10 GB") + "). La GPU y sus controladores deben soportar Vulkan 1.2 o superior. Guarda Vulkan como dispositivo y reinicia Estudio para probarlo; si falla, se utilizará CPU. ¿Continuar?" }
        onAccepted: backend.installVulkan()
    }
    JDialog {
        id: disconnectDialog
        modal:true; anchors.centerIn:Overlay.overlay; width:420; title:"Desconectar ChatGPT"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body {text:"Se cerrará la sesión local de la cuenta activa. Estudio no podrá generar resúmenes con ella hasta que vuelvas a conectarla."}
        onAccepted: backend.chatAction("disconnect","")
    }
    JDialog {
        id: ipLocationDialog
        title: "Detectar ubicación aproximada"
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(470, win.width-60)
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Se realizará una consulta HTTPS a ipapi.co, que recibirá tu IP pública. Estudio conservará solo la ciudad y las coordenadas aproximadas. No se enviará información de tus clases ni de tus cuentas. La ubicación puede ser imprecisa si usas una VPN." }
        onAccepted: backend.detectSkyLocation()
    }
    JDialog {
        id: closeChoiceDialog
        objectName: "closeChoiceDialog"
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(540, win.width-40); title: "Cerrar Estudio"
        contentItem: ColumnLayout {
            spacing: 12
            Body { Layout.fillWidth: true; text: "Puedes dejar Estudio funcionando en segundo plano o salir completamente. Si sales, se detendrá la escucha y se esperará al procesamiento pendiente." }
            RowLayout {
                Layout.fillWidth: true
                JButton { text: "Cancelar"; onClicked: closeChoiceDialog.close() }
                Item { Layout.fillWidth: true }
                JButton { text: "Segundo plano"; onClicked: { closeChoiceDialog.close(); backend.minimizeWindow() } }
                JButton { text: "Salir"; primary: true; onClicked: { closeChoiceDialog.close(); backend.stopAndExit() } }
            }
        }
    }
    JDialog {
        id: quitDialog
        modal:true; anchors.centerIn:Overlay.overlay; width:420; title:"Salir de Estudio"
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body {text:rec.active||rec.draining||win.summaryRunning?"Se detendrá la escucha y se esperará a que finalicen la transcripción y los resúmenes pendientes antes de salir.":"¿Cerrar Estudio?"}
        onAccepted: backend.stopAndExit()
    }
    Rectangle {
        id: toast
        anchors.bottom: parent.bottom; anchors.horizontalCenter: parent.horizontalCenter; anchors.bottomMargin: 48
        width: Math.min(win.width-60,620); height: toastText.implicitHeight+28; z: 100; radius: 12; visible: false
        color: "#0D2340"
        Label {id:toastText;anchors.fill:parent;anchors.margins:14;color:"white";wrapMode:Text.Wrap;textFormat:Text.PlainText;font.pixelSize:14}
        Timer {id:toastTimer;interval:6500;onTriggered:toast.visible=false}
        MouseArea {anchors.fill:parent;onClicked:toast.visible=false}
    }
    Connections {
        target: backend
        function onReleaseNotes(version, notes) { releaseNotesDialog.releaseVersion=version; releaseNotesDialog.notes=notes; releaseNotesDialog.open() }
        function onStorageOverviewReady(overview) { storageOverviewDialog.overview = overview; storageOverviewDialog.loading = false; if (!storageOverviewDialog.dismissed) storageOverviewDialog.open(); storageOverviewDialog.dismissed = false }
        function onUpdateOffer(version) { updateOfferDialog.availableVersion=version; updateOfferDialog.open() }
        function onCloseConfirmationRequested() { if (win.desktopPrefs.close === "ask") closeChoiceDialog.open(); else quitDialog.open() }
        function onAutoPermissionRequested() { if (win.canStart && !recordingPermission.opened && !modeDialog.opened && !subjectEdit.opened && !autoDialog.opened) autoDialog.open() }
        function onMessage(text,error) {if (error && storageOverviewDialog.loading) { storageOverviewDialog.loading=false; storageOverviewDialog.close(); storageOverviewDialog.dismissed=false } if (!error && win.page === "Ajustes" && (text === "Perfil guardado." || text === "Proveedor guardado." || text === "Enlace guardado." || text.indexOf("Ajustes guardados.") === 0)) return; toastText.text=text;toast.color=error?"#992C39":"#0D2340";toast.visible=true;toastTimer.restart()}
    }
}
