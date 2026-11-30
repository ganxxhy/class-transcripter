import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: win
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
    property color hoverColor: theme.hover
    property color disabledColor: theme.disabled
    property color blue: theme.accentInk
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
    palette.button: win.surface
    palette.buttonText: win.ink
    palette.highlight: win.accent
    palette.highlightedText: win.accentForeground
    palette.mid: win.line
    palette.dark: win.inputBorder
    palette.placeholderText: win.mute
    function blend(a,b,t) { return Qt.rgba(a.r+(b.r-a.r)*t,a.g+(b.g-a.g)*t,a.b+(b.b-a.b)*t,1) }
    property color selectedColor: blend(surface,accent,darkTheme ? .22 : .13)
    property color recordColor: darkTheme ? "#FF9195" : "#B42334"
    property color recordBg: blend(surface,recordColor,.12)
    property bool activelyRecording: !!rec.recording
    property bool waitingSchedule: !!rec.active && !rec.recording && rec.mode === "auto"
    readonly property var modelPreparation: rec.modelPreparation || ({})
    readonly property string preparationLabel: modelPreparation.phase === "downloading" ? "Descargando modelo" : modelPreparation.phase === "checking" ? "Comprobando modelo" : "Cargando modelo"
    property string recordingLabel: rec.status === "Error de inicio" ? "Error de inicio" : activelyRecording ? "Grabando" : waitingSchedule ? "Automático en espera" : rec.active ? "Iniciando captura" : rec.draining ? "Transcribiendo" : rec.loading ? preparationLabel : !rec.modelReady ? "Modelo no disponible" : "En espera"
    property string recordingDetail: activelyRecording ? (rec.subject || "Clase activa")+" · "+clock(rec.seconds) : waitingSchedule ? "Se iniciará al llegar una clase" : rec.draining ? "Procesando audio pendiente" : rec.loading ? "Cargando Whisper" : !rec.modelReady ? "Revisa el registro o reintenta" : "Micrófono inactivo"
    property var dash: backend.model
    property var rec: backend.state
    property var cfg: backend.settings
    property var detail: backend.detail
    property string page: "Inicio"
    property string query: ""
    property string subjectFilter: ""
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
    function showWelcome() { welcomeDialog.open() }
    function navigate(p) {
        if (page !== p) {
            backend.closeClass()
            page = p
            scroll.contentY = 0
        }
    }
    function openSettings(section) {
        navigate("Ajustes")
        Qt.callLater(function() { if (page === "Ajustes" && pageLoader.item) pageLoader.item.goToSection(section) })
    }
    function openClass(id) {
        page = "Clases"
        backend.openClass(id)
        scroll.contentY = 0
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
    function filteredTasks(exams) {
        var out=[]
        for(var i=0;i<dash.tasks.length;i++) {
            var t=dash.tasks[i]
            if (exams ? t.type === "examen" : t.type !== "examen") out.push(t)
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
    onClosing: function(event) { if (!allowClose && backend) { event.accepted=false; backend.requestClose() } }
    onVisibilityChanged: function() {
        if (backend) backend.visible(win.visibility !== Window.Minimized && win.visibility !== Window.Hidden)
    }
    Shortcut { sequence: "Ctrl+K"; onActivated: { search.forceActiveFocus(); search.selectAll() } }
    Shortcut { sequence: "Ctrl+1"; onActivated: navigate("Inicio") }
    Shortcut { sequence: "Ctrl+2"; onActivated: navigate("Grabaciones") }
    Shortcut { sequence: "Ctrl+Q"; onActivated: quitDialog.open() }

    component JIcon : Image {
        property string symbol: "home"
        property color tint: win.blue
        source: symbol ? "image://jornada-icons/"+symbol+"/"+String(tint).slice(1) : ""
        sourceSize.width: 22
        sourceSize.height: 22
        fillMode: Image.PreserveAspectFit
        width: 19
        height: 19
        Accessible.ignored: true
    }
    component Small : Label {
        color: win.mute
        font.pixelSize: 12
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }
    component Body : Label {
        color: win.ink
        font.pixelSize: 14
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }
    component Head : Label {
        color: win.ink
        font.family: displayFont
        font.pixelSize: 23
        font.weight: Font.DemiBold
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }
    component JButton : Button {
        id: action
        property bool primary: false
        property bool danger: false
        property bool subtle: false
        property string symbol: ""
        readonly property color buttonFill: !enabled ? win.disabledColor : primary ? (down ? win.accentPressed : hovered ? win.accentHover : win.accent) : down ? win.selectedColor : hovered ? win.hoverColor : subtle ? "transparent" : win.paper
        readonly property color buttonInk: !enabled ? win.mute : primary ? win.accentForeground : danger ? win.dangerColor : win.ink
        font.family: uiFont
        font.pixelSize: 13
        font.weight: Font.DemiBold
        implicitHeight: 38
        leftPadding: 13
        rightPadding: 13
        padding: 8
        contentItem: RowLayout {
            spacing: 7
            JIcon { symbol: action.symbol; visible: action.symbol !== ""; tint: action.primary ? action.buttonInk : !action.enabled ? win.mute : action.danger ? win.dangerColor : win.blue; Layout.preferredWidth: 16; Layout.preferredHeight: 16 }
            Label { objectName: "buttonLabel"; text: action.text; color: action.buttonInk; font: action.font; horizontalAlignment: Text.AlignHCenter; Layout.fillWidth: true; textFormat: Text.PlainText }
        }
        background: Rectangle {
            radius: 11
            color: action.buttonFill
            border.color: action.visualFocus ? win.blue : "transparent"
            border.width: action.visualFocus ? 2 : 0
        }
        opacity: enabled ? 1 : .65
    }
    component JField : TextField {
        id: field
        color: win.ink; placeholderTextColor: win.mute
        selectionColor: win.accent; selectedTextColor: win.accentForeground
        leftPadding: 12; rightPadding: 12; topPadding: 8; bottomPadding: 8
        opacity: enabled ? 1 : .55
        background: Rectangle { implicitHeight: 40; radius: 11; color: field.enabled ? win.surface : win.disabledColor; border.color: field.activeFocus ? win.blue : win.inputBorder; border.width: field.activeFocus ? 2 : 1 }
    }
    component JArea : TextArea {
        id: area
        color: win.ink; placeholderTextColor: win.mute
        selectionColor: win.accent; selectedTextColor: win.accentForeground
        padding: 12
        opacity: enabled ? 1 : .55
        background: Rectangle { radius: 11; color: win.paper; border.color: area.activeFocus ? win.blue : win.line; border.width: area.activeFocus ? 2 : 1 }
    }
    component JCheck : CheckBox {
        id: check
        spacing: 9; padding: 4; implicitHeight: 30
        indicator: Rectangle {
            x: check.leftPadding; y: (check.height-height)/2; width: 21; height: 21; radius: 7
            color: !check.enabled ? win.disabledColor : check.checked ? win.accent : win.surface
            border.color: check.activeFocus ? win.blue : check.checked ? win.accent : win.inputBorder
            border.width: check.activeFocus ? 2 : 1
            opacity: check.enabled ? 1 : 0.75
            Text { anchors.centerIn: parent; text: check.checked ? "✓" : ""; color: check.enabled ? win.accentForeground : win.mute; font.pixelSize: 16; font.bold: true }
        }
        contentItem: Label { text: check.text; color: check.enabled ? win.ink : win.mute; font: check.font; leftPadding: check.indicator.width+check.spacing; verticalAlignment: Text.AlignVCenter; opacity: check.enabled ? 1 : 0.8 }
        opacity: enabled ? 1 : .55
        background: Rectangle { radius: 9; color: check.enabled && check.hovered ? win.paper : "transparent" }
    }
    component DesktopSwitch : Switch {
        id: desktopSwitch
        property string preference: ""
        Layout.fillWidth: true
        spacing: 10; padding: 2; implicitHeight: Math.max(34, contentItem.implicitHeight+4)
        opacity: enabled ? 1 : .55
        onToggled: backend.setDesktopPreference(preference, checked)
        indicator: Rectangle {
            x: desktopSwitch.leftPadding; y: (desktopSwitch.height-height)/2
            width: 42; height: 24; radius: 12
            color: desktopSwitch.checked ? win.accent : "#748398"
            border.width: desktopSwitch.visualFocus ? 2 : 0; border.color: win.blue
            Rectangle { width: 18; height: 18; radius: 9; y: 3; x: 3 + 18*desktopSwitch.visualPosition; color: desktopSwitch.checked ? win.accentForeground : "white"; Behavior on x { NumberAnimation { duration: 120 } } }
        }
        contentItem: Label { text: desktopSwitch.text; color: desktopSwitch.enabled ? win.ink : win.mute; font: desktopSwitch.font; leftPadding: desktopSwitch.indicator.width+desktopSwitch.spacing; verticalAlignment: Text.AlignVCenter; wrapMode: Text.Wrap; textFormat: Text.PlainText }
        background: Rectangle { radius: 9; color: desktopSwitch.enabled && desktopSwitch.hovered ? win.paper : "transparent" }
    }
    component AutoSummaryControl : ColumnLayout {
        Layout.fillWidth: true
        spacing: 5
        Switch {
            id: automaticSwitch
            objectName: "autoSummarySwitch"
            Layout.fillWidth: true
            text: "Generar resúmenes automáticamente"
            checked: !!dash.autoSummaries
            enabled: !backend.busy
            onToggled: backend.setAutoSummaries(checked)
            spacing: 10
            padding: 2
            font.weight: Font.DemiBold
            implicitHeight: Math.max(34, contentItem.implicitHeight + topPadding + bottomPadding)
            opacity: enabled ? 1 : .55
            indicator: Rectangle {
                id: switchTrack
                objectName: "autoSummaryTrack"
                x: automaticSwitch.leftPadding
                y: (automaticSwitch.height-height)/2
                width: 42; height: 24; radius: height/2
                color: automaticSwitch.checked ? win.accent : "#748398"
                border.width: automaticSwitch.visualFocus ? 2 : 0
                border.color: win.blue
                Rectangle {
                    width: 18; height: 18; radius: width/2
                    y: (parent.height-height)/2
                    x: 3 + (parent.width-width-6)*automaticSwitch.visualPosition
                    color: automaticSwitch.checked ? win.accentForeground : "#FFFFFF"
                    Behavior on x { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                }
            }
            contentItem: Label {
                text: automaticSwitch.text
                color: automaticSwitch.enabled ? win.ink : win.mute
                font: automaticSwitch.font
                leftPadding: automaticSwitch.indicator.width+automaticSwitch.spacing
                verticalAlignment: Text.AlignVCenter
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
            background: Rectangle { radius: 9; color: automaticSwitch.enabled && automaticSwitch.hovered ? win.paper : "transparent" }
        }
        Small {
            Layout.fillWidth: true
            text: !dash.autoSummaries ? "Desactivado · Solo se generan resúmenes cuando los solicitas." : !cfg.localSummaries ? "Activado · Requiere configurar un proveedor de IA." : "Activado · Se generan al finalizar las nuevas transcripciones y pueden consumir tokens o cuota del proveedor."
        }
    }
    component JCombo : ComboBox {
        id: combo
        property var disabledIndexes: []
        function optionAvailable(i) { return disabledIndexes.indexOf(i) === -1 }
        implicitHeight: 40; leftPadding: 12; rightPadding: 34
        contentItem: Label { text: combo.displayText; font: combo.font; color: combo.enabled && combo.optionAvailable(combo.currentIndex) ? win.ink : win.mute; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
        indicator: Canvas {
            id: comboArrow
            x: combo.width-width-13; y: (combo.height-height)/2; width: 12; height: 8
            Connections { target: win; function onThemeChanged() { comboArrow.requestPaint() } }
            onPaint: { var c=getContext("2d"); c.clearRect(0,0,width,height); c.beginPath(); c.moveTo(1,1); c.lineTo(6,6); c.lineTo(11,1); c.strokeStyle=win.mute; c.lineWidth=1.6; c.lineCap="round"; c.stroke() }
        }
        opacity: enabled ? 1 : .55
        background: Rectangle { radius: 11; color: combo.enabled ? win.surface : win.disabledColor; border.color: combo.visualFocus || combo.popup.visible ? win.blue : win.inputBorder; border.width: combo.visualFocus || combo.popup.visible ? 2 : 1 }
        delegate: ItemDelegate {
            id: option
            required property int index
            width: ListView.view ? ListView.view.width : combo.width-12
            enabled: combo.optionAvailable(index)
            opacity: enabled ? 1 : .55
            text: combo.textAt(index); implicitHeight: 36; highlighted: enabled && combo.highlightedIndex===index
            contentItem: Label { text: option.text; color: option.enabled ? win.ink : win.mute; font: combo.font; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter }
            background: Rectangle { radius: 8; color: !option.enabled ? "transparent" : option.highlighted || option.hovered ? win.selectedColor : option.index===combo.currentIndex ? win.hoverColor : "transparent" }
        }
        popup: Popup {
            popupType: Popup.Item
            y: combo.height+4; width: combo.width; padding: 5
            height: Math.min(280, list.contentHeight+10, win.height-50)
            contentItem: ListView { id: list; clip: true; model: combo.popup.visible ? combo.delegateModel : null; currentIndex: combo.highlightedIndex; ScrollIndicator.vertical: ScrollIndicator {} }
            background: Rectangle { radius: 13; color: win.surface; border.color: win.inputBorder }
        }
    }
    component JSpin : SpinBox {
        id: spin
        implicitHeight: 40; leftPadding: 35; rightPadding: 35
        opacity: enabled ? 1 : .55
        background: Rectangle { radius: 11; color: spin.enabled ? win.surface : win.disabledColor; border.color: spin.activeFocus ? win.blue : win.inputBorder; border.width: spin.activeFocus ? 2 : 1 }
        contentItem: TextInput { text: spin.textFromValue(spin.value,spin.locale); color: win.ink; selectionColor: win.accent; selectedTextColor: win.accentForeground; horizontalAlignment: Qt.AlignHCenter; verticalAlignment: Qt.AlignVCenter; readOnly: !spin.editable; validator: spin.validator; inputMethodHints: Qt.ImhFormattedNumbersOnly; font: spin.font }
        up.indicator: Rectangle { x: spin.width-width-3; y: 3; width: 31; height: spin.height-6; radius: 8; color: spin.up.pressed ? win.selectedColor : win.paper; Text { anchors.centerIn: parent; text: "+"; color: win.ink; font.pixelSize: 18 } }
        down.indicator: Rectangle { x: 3; y: 3; width: 31; height: spin.height-6; radius: 8; color: spin.down.pressed ? win.selectedColor : win.paper; Text { anchors.centerIn: parent; text: "−"; color: win.ink; font.pixelSize: 18 } }
    }
    component JDialog : Dialog {
        id: panel
        popupType: Popup.Item
        padding: 20
        background: Rectangle { color: win.surface; radius: 20; border.color: win.line }
        header: Label { text: panel.title; color: win.ink; font.family: displayFont; font.pixelSize: 21; font.weight: Font.DemiBold; padding: 20; bottomPadding: 5; wrapMode: Text.Wrap }
        footer: DialogButtonBox { spacing: 9; padding: 16; alignment: Qt.AlignRight; delegate: JButton { primary: DialogButtonBox.buttonRole === DialogButtonBox.AcceptRole } background: Rectangle { color: "transparent" } }
        Overlay.modal: Rectangle { color: "#660D2340" }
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
    component SoftShadow : BorderImage {
        anchors.fill: parent
        anchors.leftMargin: -24; anchors.rightMargin: -24
        anchors.topMargin: -20; anchors.bottomMargin: -24
        z: -1
        source: win.darkTheme ? "assets/card-shadow-dark.png" : "assets/card-shadow-light.png"
        border.left: 48; border.right: 48; border.top: 44; border.bottom: 48
        horizontalTileMode: BorderImage.Stretch; verticalTileMode: BorderImage.Stretch
        opacity: win.darkTheme ? .85 : .72
    }
    component JMenuItem : MenuItem {
        id: mi
        padding: 10; implicitHeight: 38
        contentItem: Label { text: mi.text; color: mi.enabled ? win.ink : win.mute; font: mi.font; verticalAlignment: Text.AlignVCenter }
        opacity: enabled ? 1 : .5
        background: Rectangle { radius: 8; color: mi.enabled && (mi.highlighted || mi.hovered) ? win.selectedColor : "transparent" }
    }
    component JMenu : Menu {
        popupType: Popup.Item
        padding: 5; width: 220
        background: Rectangle { radius: 13; color: win.surface; border.color: win.inputBorder }
    }
    component JTab : TabButton {
        id: tab
        implicitHeight: 40; padding: 8
        contentItem: Label { text: tab.text; color: tab.checked ? win.blue : win.mute; font.weight: tab.checked ? Font.DemiBold : Font.Normal; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
        background: Rectangle { radius: 10; color: tab.checked ? win.selectedColor : tab.hovered ? win.hoverColor : "transparent"; border.color: tab.visualFocus ? win.blue : "transparent"; border.width: tab.visualFocus ? 2 : 0 }
    }
    component Card : Rectangle {
        id: card
        default property alias content: body.data
        property int inset: 20
        color: win.surface; radius: 18
        border.width: 0
        implicitHeight: body.implicitHeight + 2*inset
        implicitWidth: body.implicitWidth + 2*inset
        property Item shadowItem: SoftShadow { parent: card }
        ColumnLayout { id: body; anchors.fill: parent; anchors.margins: card.inset; spacing: 13 }
    }
    component Section : RowLayout {
        property string symbol: "book"
        property string label: ""
        property string caption: ""
        spacing: 8
        JIcon { symbol: parent.symbol; Layout.preferredWidth: 19; Layout.preferredHeight: 19 }
        Body { text: parent.label; font.weight: Font.Bold; Layout.fillWidth: true }
        Small { text: parent.caption; visible: text !== "" }
    }
    component Pill : Rectangle {
        property string label: ""
        property color tint: "#54657B"
        implicitHeight: 25
        implicitWidth: pillText.implicitWidth+18
        radius: 12
        color: win.blend(win.surface,tint,win.darkTheme ? .22 : .12)
        Label { id: pillText; anchors.centerIn: parent; text: parent.label; font.pixelSize: 11; font.weight: Font.DemiBold; color: win.darkTheme ? win.blend(Qt.color(parent.tint),Qt.color("#FFFFFF"),.48) : Qt.darker(parent.tint,1.35); textFormat: Text.PlainText }
    }
    component Empty : Rectangle {
        property string label: "No hay datos todavía."
        Layout.fillWidth: true
        implicitHeight: Math.max(64, emptyText.implicitHeight+24)
        radius: 12
        color: win.paper
        Body { id: emptyText; anchors.fill: parent; anchors.margins: 12; text: parent.label; color: win.mute; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
    }
    component SkeletonBlock : Rectangle {
        id: skeleton
        property int lines: 4
        Layout.fillWidth: true
        implicitHeight: 20 + lines*30
        radius: 14
        color: win.paper
        opacity: 0.95
        SequentialAnimation on opacity { loops: Animation.Infinite; running: skeleton.visible && win.visibility !== Window.Minimized; NumberAnimation { to: 0.72; duration: 650 } NumberAnimation { to: 0.95; duration: 650 } }
        Column {
            id: skeletonColumnBody
            anchors.fill: parent; anchors.margins: 16; spacing: 12
            Repeater {
                model: skeleton.lines
                Rectangle {
                    required property int index
                    width: index === skeleton.lines - 1 ? skeletonColumnBody.width*0.58 : skeletonColumnBody.width
                    height: index === 0 ? 16 : 12
                    radius: 6
                    color: win.blend(win.paper, win.line, 0.45)
                }
            }
        }
    }
    component Separator : Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: win.line }
    component PageTitle : ColumnLayout {
        property string label: ""
        property string description: ""
        spacing: 5
        Layout.fillWidth: true
        Head { text: parent.label; color: win.skyText; font.pixelSize: 33; Layout.fillWidth: true }
        Body { text: parent.description; color: win.skyMuted; Layout.fillWidth: true; visible: text !== "" }
    }
    component ScheduleRow : RowLayout {
        id: sr
        property var slot: ({start:"",end:"",subject:"",room:"",color:"#2563EB"})
        spacing: 9
        Label { text: sr.slot.start; font.family: monoFont; font.pixelSize: 12; color: win.mute; Layout.preferredWidth: 49 }
        Rectangle { width: 8; height: 8; radius: 4; color: sr.slot.color }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 1
            Body { text: sr.slot.subject; font.pixelSize: 13; Layout.fillWidth: true; maximumLineCount: 2; elide: Text.ElideRight }
            Small { text: sr.slot.end+(sr.slot.room ? " · "+sr.slot.room : ""); Layout.fillWidth: true; elide: Text.ElideRight }
        }
        Pill { label: sr.slot.status || ""; visible: label !== ""; tint: win.statusTint(label) }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        TapHandler { acceptedButtons: Qt.LeftButton; onTapped: { if (canEdit) scheduleDialogFor(sr.slot); else slotActions.popup() } }
        TapHandler { acceptedButtons: Qt.RightButton; onTapped: slotActions.popup() }
        JMenu { id: slotActions
            JMenuItem { text: rec.active ? "Cambiar a esta asignatura" : "Grabar esta asignatura"; enabled: !backend.busy && (rec.active || win.canStart) && !!sr.slot.subjectId; onTriggered: startForSubject(sr.slot.subjectId) }
            JMenuItem { text: "Editar franja"; enabled: canEdit; onTriggered: scheduleDialogFor(sr.slot) }
            JMenuItem { text: "Eliminar franja"; enabled: canEdit; onTriggered: {confirmDelete.kind="slot";confirmDelete.slotIndex=sr.slot.index;confirmDelete.open()} }
        }
    }
    component TaskRow : RowLayout {
        id: tr
        property var item: ({id:"",key:"",classId:"",title:"",subject:"",date:"",detail:"",duration:"",status:"",type:"",label:"",done:false,color:"#2563EB"})
        property bool compact: false
        spacing: 8
        JCheck { checked: tr.item.done; enabled: !backend.busy; onClicked: backend.setTask(tr.item.key,checked); Accessible.name: "Completar "+tr.item.title; Layout.alignment: Qt.AlignTop }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 2
            Body { text: tr.item.title; Layout.fillWidth: true; font.strikeout: tr.item.done; color: tr.item.done ? win.mute : win.ink; font.pixelSize: 13 }
            Small { text: (tr.item.date || "Sin fecha")+" · "+tr.item.subject; Layout.fillWidth: true }
            Small { text: tr.item.detail; visible: !tr.compact && text !== ""; Layout.fillWidth: true }
            TapHandler { acceptedButtons: Qt.LeftButton; onTapped: if(!backend.busy) win.openClass(tr.item.classId) }
            HoverHandler { cursorShape: Qt.PointingHandCursor }
        }
        Pill { label: tr.item.label; tint: tr.item.type === "examen" ? "#B45309" : "#E0560F"; Layout.alignment: Qt.AlignTop }
        JButton { text: "Ver clase"; visible: !tr.compact; enabled: !backend.busy; onClicked: win.openClass(tr.item.classId) }
    }
    component ClassRow : Rectangle {
        id: cr
        property var item: ({id:"",key:"",classId:"",title:"",subject:"",date:"",detail:"",duration:"",status:"",type:"",label:"",done:false,color:"#2563EB"})
        implicitHeight: Math.max(70, classLayout.implicitHeight+20)
        radius: 12
        color: classHover.hovered ? win.hoverColor : win.paper
        border.width: 0
        HoverHandler { id: classHover; cursorShape: Qt.PointingHandCursor }
        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            cursorShape: Qt.PointingHandCursor
            onClicked: function(mouse) {
                if (mouse.button === Qt.LeftButton) { if (!backend.busy) win.openClass(cr.item.id) }
                else classActions.popup()
            }
        }
        JMenu { id: classActions
            JMenuItem { text: "Abrir clase"; enabled: !backend.busy; onTriggered: win.openClass(cr.item.id) }
            JMenuItem { text: "Generar resumen"; enabled: !backend.busy && !backend.summarizing && !cr.item.active && !cr.item.processing && !cr.item.ready && cr.item.segments>0 && !!cfg.localSummaries; onTriggered: backend.generateSummary(cr.item.id) }
            JMenuItem { text: "Mover a otra asignatura"; enabled: !backend.busy && !cr.item.active && !cr.item.processing && !(backend.summarizing && backend.summaryTarget===cr.item.id) && dash.subjects.length>0; onTriggered: {moveDialog.classId=cr.item.id;movePicker.currentIndex=Math.max(0,idx(dash.subjects,cr.item.subjectId,"id"));moveDialog.open()} }
            JMenuItem { text: "Eliminar clase"; enabled: !backend.busy && !cr.item.active && !cr.item.processing && !(backend.summarizing && backend.summaryTarget===cr.item.id); onTriggered: {confirmDelete.kind="class";confirmDelete.itemId=cr.item.id;confirmDelete.open()} }
        }
        RowLayout {
            id: classLayout
            anchors.fill: parent; anchors.margins: 12; spacing: 12
            Rectangle { width: 4; Layout.fillHeight: true; radius: 2; color: cr.item.color }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 4
                Body { text: cr.item.title; font.weight: Font.DemiBold; Layout.fillWidth: true }
                Small { text: cr.item.subject+" · "+cr.item.date+" · "+cr.item.duration; Layout.fillWidth: true }
            }
            Pill { label: win.classStatus(cr.item); tint: win.statusTint(label) }
            JButton { text: "Abrir"; symbol: "arrow"; subtle: true; enabled: !backend.busy; onClicked: win.openClass(cr.item.id) }
            JButton { text: "⋯"; subtle: true; font.pixelSize: 20; Accessible.name: "Acciones de la clase"; Layout.preferredWidth: 38; Layout.preferredHeight: 38; padding: 3; onClicked: classActions.popup(); ToolTip.visible: hovered; ToolTip.text: "Más acciones" }
        }
    }
    component DayArc : Canvas {
        id: arc
        property var slots: []
        property int currentMinute: 0
        Layout.fillWidth: true
        Layout.preferredHeight: 190
        readonly property int firstMinute: {
            var earliest = 480
            for (var i = 0; i < slots.length; i++)
                earliest = Math.min(earliest, Math.floor(slots[i].startMin / 60) * 60)
            return earliest
        }
        readonly property int lastMinute: 1440
        readonly property real centerX: width / 2
        readonly property real centerY: height - 35
        readonly property real radiusX: Math.max(0, Math.min(width / 2 - 25, 235))
        readonly property real radiusY: Math.max(0, Math.min(120, centerY - 24))
        readonly property var tickMinutes: {
            var values = []
            for (var t = firstMinute; t <= lastMinute; t += 240) values.push(t)
            if (values[values.length - 1] !== lastMinute) values.push(lastMinute)
            return values
        }
        function arcPoint(t) {
            var angle = Math.PI * (1 - (t - firstMinute) / (lastMinute - firstMinute))
            return {x: centerX + radiusX * Math.cos(angle), y: centerY - radiusY * Math.sin(angle)}
        }
        Repeater {
            model: arc.tickMinutes
            Label {
                required property int modelData
                text: ("0" + Math.floor(modelData / 60)).slice(-2) + ":00"
                font.family: monoFont
                font.pixelSize: 11
                color: win.mute
                x: arc.arcPoint(modelData).x - width / 2
                y: arc.centerY + 10
                visible: arc.radiusX > 0 && arc.radiusY > 0
            }
        }
        Connections { target: win; function onThemeChanged() { arc.requestPaint() } }
        onSlotsChanged: requestPaint()
        onCurrentMinuteChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            var c=getContext("2d"); c.clearRect(0,0,width,height)
            var min=firstMinute, max=lastMinute
            if (radiusX<=0 || radiusY<=0) return
            function point(t) { return arc.arcPoint(t) }
            function path(a,b,stroke,w) {
                var p=point(a); c.beginPath(); c.moveTo(p.x,p.y)
                for(var j=1;j<=48;j++){p=point(a+(b-a)*j/48);c.lineTo(p.x,p.y)}
                c.lineWidth=w; c.lineCap="round"; c.strokeStyle=stroke; c.stroke()
            }
            path(min,max,win.line,8)
            for(var k=0;k<slots.length;k++) {
                var s=slots[k]; path(s.startMin+2,s.endMin-2,s.color,8)
            }
            if (currentMinute>=min && currentMinute<=max) {
                var now=point(currentMinute); var halo=c.createRadialGradient(now.x,now.y,6,now.x,now.y,24); halo.addColorStop(0,"rgba(255,160,91,0.42)"); halo.addColorStop(1,"rgba(255,122,47,0)")
                c.beginPath(); c.arc(now.x,now.y,24,0,Math.PI*2); c.fillStyle=halo; c.fill()
                var glow=c.createRadialGradient(now.x-3,now.y-4,0,now.x,now.y,11); glow.addColorStop(0,"#FFD2A8"); glow.addColorStop(.58,"#FF7A2F"); glow.addColorStop(1,"#F25F1A")
                c.beginPath(); c.arc(now.x,now.y,10,0,Math.PI*2); c.fillStyle=glow; c.fill()
            }
        }
    }
    component Wave : Rectangle {
        id: wave
        property real level: 0
        property bool listening: false
        property var history: Array(45).fill(0)
        Layout.fillWidth: true
        implicitHeight: 126
        color: win.paper; radius: 18
        onListeningChanged: if (!listening) history=Array(45).fill(0)
        onHistoryChanged: waveform.requestPaint()
        Connections { target: backend; enabled: wave.listening && wave.visible; function onAudioLevelChanged() { wave.history=wave.history.slice(1).concat([backend.audioLevel]) } }
        Connections { target: win; function onThemeChanged() { waveform.requestPaint() } }
        Canvas {
            id: waveform
            anchors.fill: parent; anchors.margins: 16
            renderTarget: Canvas.Image
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onPaint: {
                var c=getContext("2d"); c.clearRect(0,0,width,height)
                if(width<=0 || height<=0) return
                var gap=width/45
                c.lineWidth=Math.min(6,gap*.55); c.lineCap="round"
                c.strokeStyle=wave.listening ? win.teal : win.line
                c.beginPath()
                for(var i=0;i<45;i++) {
                    var h=Math.max(2,height*(wave.listening ? .02+.93*wave.history[i] : .02))
                    var x=(i+.5)*gap
                    c.moveTo(x,(height-h)/2); c.lineTo(x,(height+h)/2)
                }
                c.stroke()
            }
        }
    }

    footer: Rectangle {
        id: activityBar
        objectName: "activityBar"
        color: win.activityStyle.background
        implicitHeight: 40
        RowLayout {
            anchors.fill: parent; anchors.leftMargin: 17; anchors.rightMargin: 17; spacing: 12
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
                text: "Registro"; font.family: uiFont; font.pixelSize: 12; font.weight: Font.DemiBold
                implicitHeight: 30; padding: 6
                contentItem: RowLayout {
                    spacing: 6
                    JIcon { symbol: "log"; tint: "#C2D0E2"; Layout.preferredWidth: 15; Layout.preferredHeight: 15 }
                    Label { text: footerLog.text; color: "#F2F5FA"; font: footerLog.font; verticalAlignment: Text.AlignVCenter }
                }
                background: Rectangle { radius: 8; color: footerLog.hovered || footerLog.down ? Qt.rgba(1,1,1,.10) : "transparent"; border.width: footerLog.visualFocus ? 2 : 0; border.color: "#C2D0E2" }
                onClicked: navigate("Registro")
            }
        }
    }
    RowLayout {
        anchors.fill: parent; spacing: 0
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
                                Layout.fillWidth: true; implicitHeight: 36
                                leftPadding: 12; rightPadding: 9
                                text: modelData.name
                                highlighted: win.page === modelData.name
                                onClicked: win.navigate(modelData.name)
                                Accessible.name: text
                                contentItem: RowLayout {
                                    spacing: 10
                                    JIcon { symbol: nav.modelData.icon; tint: nav.highlighted ? win.blue : win.mute; Layout.preferredWidth: 18; Layout.preferredHeight: 18 }
                                    Body { text: nav.text; color: nav.highlighted ? win.blue : win.ink; font.weight: nav.highlighted ? Font.Bold : Font.Medium; Layout.fillWidth: true }
                                    Rectangle { visible: nav.text === "Grabaciones" && rec.active; color: win.activelyRecording ? "#E5484D" : win.sun; width: 8; height: 8; radius: 4 }
                                }
                                background: Rectangle { radius: 9; color: nav.highlighted ? win.selectedColor : nav.hovered ? win.hoverColor : "transparent"; border.color: nav.visualFocus ? win.blue : "transparent"; border.width: nav.visualFocus ? 2 : 0 }
                            }
                        }
                    }
                }
                Rectangle {
                    id: statusPanel
                    objectName: "statusPanel"
                    Layout.fillWidth: true
                    Layout.topMargin: 5
                    implicitHeight: statusContent.implicitHeight + 24
                    radius: 14
                    color: win.activelyRecording ? win.recordBg : win.surface
                    property Item shadowItem: SoftShadow { parent: statusPanel; opacity: win.darkTheme ? .65 : .55 }
                    ColumnLayout {
                        id: statusContent
                        anchors.fill: parent; anchors.margins: 12; spacing: 6
                        RowLayout {
                            Layout.fillWidth: true; spacing: 7
                            Rectangle { width: 8; height: 8; radius: 4; color: win.darkTheme ? win.activityStyle.foreground : win.activityKind === "idle" ? win.mute : win.activityKind === "auto" ? win.teal : win.activityKind === "recording" || win.activityKind === "error" ? win.dangerColor : win.activityKind === "transcription" ? "#087EA4" : win.warningColor }
                            Body { text: win.activityLabel; font.weight: Font.DemiBold; Layout.fillWidth: true; font.pixelSize: 13 }
                        }
                        Small { text: win.activityDescription; Layout.fillWidth: true; maximumLineCount: 2; elide: Text.ElideRight }
                        Small {
                            visible: win.quickStatusPanel && (win.activityKind === "idle" || win.activityKind === "auto")
                            text: dash.nextClass && dash.nextClass.subject ? "Próxima franja · " + win.nextClassText : win.nextClassText
                            Layout.fillWidth: true; maximumLineCount: 3; elide: Text.ElideRight
                        }
                        Small {
                            visible: win.quickStatusPanel && (win.activityKind === "idle" || win.activityKind === "auto")
                            text: (cfg.model ? "Whisper: "+cfg.model : "Whisper local") + (cfg.localSummaries && cfg.providerName ? " · "+cfg.providerName : cfg.providerName ? " · Sin IA local" : "")
                            Layout.fillWidth: true; maximumLineCount: 2; elide: Text.ElideRight; font.pixelSize: 11
                        }
                        JButton {
                            objectName: "statusPrimaryAction"
                            text: win.primaryStatusAction; primary: win.quickStatusPanel && win.activityKind === "idle"
                            implicitHeight: 32; Layout.fillWidth: true; enabled: !win.activityClassId || !backend.busy
                            onClicked: win.openStatusPrimary()
                        }
                        JButton {
                            objectName: "statusSecondaryAction"
                            visible: win.quickStatusPanel
                            text: win.secondaryStatusAction; subtle: true; danger: !!rec.active
                            implicitHeight: 30; Layout.fillWidth: true; font.pixelSize: 12
                            enabled: rec.active ? !backend.busy : win.activityKind !== "idle" || !dash.schedule.length || win.canStart
                            onClicked: win.openStatusSecondary()
                        }
                    }
                }
            }
        }
        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true
            gradient: Gradient { GradientStop { position: 0; color: win.skyTop } GradientStop { position: 0.55; color: win.skyMiddle } GradientStop { position: 1; color: win.skyBottom } }
            Repeater {
                model: 22
                Rectangle { required property int index; x: parent.width*((index*73+11)%101)/101; y: parent.height*.48*((index*37+7)%97)/97; width: index%3===0 ? 2 : 1; height: width; radius: width/2; color: "white"; opacity: dash.sky.stars*(index%3===0?.85:.45) }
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
                            JField { id: search; Layout.fillWidth: true; placeholderText: "Buscar en tus clases…"; font.pixelSize: 12; padding: 3; background: null; onTextEdited: {win.query=text; if (text.length) {backend.closeClass();win.navigate("Clases")}} }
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
                    contentWidth: width
                    contentHeight: pageColumn.implicitHeight
                    flickableDirection: Flickable.VerticalFlick
                    boundsBehavior: Flickable.StopAtBounds
                    readonly property bool hasOverflow: height > 0 && contentHeight > height + 0.5
                    // The existing 25 px page margin is the scrollbar gutter.
                    // Keep the content width stable when the scrollbar appears.
                    ScrollBar.vertical: ScrollBar {
                        id: verticalBar
                        objectName: "pageScrollBar"
                        width: 14
                        padding: 3; topPadding: 6; bottomPadding: 6
                        policy: scroll.hasOverflow ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
                        visible: scroll.hasOverflow
                        interactive: true
                        hoverEnabled: true
                        opacity: 1
                        minimumSize: Math.min(1, 28 / Math.max(1, height - topPadding - bottomPadding))
                        background: Rectangle {
                            radius: width / 2
                            color: Qt.rgba(win.accent.r, win.accent.g, win.accent.b, verticalBar.hovered || verticalBar.pressed ? 0.14 : 0.08)
                        }
                        contentItem: Rectangle {
                            objectName: "pageScrollThumb"
                            implicitWidth: 8; implicitHeight: 28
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
                            sourceComponent: win.page === "Inicio" ? homePage : win.page === "Horario" ? schedulePage : win.page === "Grabaciones" ? recordingPage : win.page === "Tareas" || win.page === "Exámenes" ? taskPage : win.page === "Estadísticas" ? statsPage : win.page === "Ajustes" ? settingsPage : win.page === "Registro" ? logPage : libraryPage
                        }
                    }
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
        id: homePage
        ColumnLayout {
            spacing: 15
            PageTitle { label: dash.greeting+(dash.name ? ", "+dash.name.split(" ")[0] : ""); description: dash.today.length+" clases en tu horario de hoy · "+dash.pending.length+" tareas y exámenes pendientes." }
            RowLayout {
                Layout.fillWidth: true; spacing: 13
                Card {
                    Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true
                    Section { symbol: "chart"; label: "Tu jornada"; caption: dash.timeLabel }
                    DayArc { slots: dash.today; currentMinute: dash.nowMin }
                    Head { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: rec.active && rec.subject ? "Grabando "+rec.subject : dash.current.subject ? "Ahora toca "+dash.current.subject : dash.upcoming.subject ? "Próxima: "+dash.upcoming.subject : "Tu día está libre"; font.pixelSize: 24 }
                    Small { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: dash.current.subject ? "Hasta las "+dash.current.end+(dash.current.room ? " · "+dash.current.room : "") : dash.upcoming.subject ? "A las "+dash.upcoming.start+(dash.upcoming.room ? " · "+dash.upcoming.room : "") : "No hay más clases programadas hoy." }
                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        JButton { primary: true; text: rec.active ? "Ver grabación" : "Graba una clase"; enabled: rec.active || win.canStart; symbol: rec.active ? "" : "mic"; onClicked: { if(rec.active) navigate("Grabaciones"); else beginRecording() } }
                        JButton { text: "Horario"; symbol: "calendar"; onClicked: navigate("Horario") }
                    }
                    Small { visible: !rec.active && !rec.modelReady; text: rec.loading ? "Preparando el modelo de voz…" : "El modelo de voz no está listo. Revisa Grabaciones."; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter }
                    Item { Layout.fillHeight: true }
                }
                ColumnLayout {
                    Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true; spacing: 12
                    Card {
                        Layout.fillWidth: true; Layout.fillHeight: true; inset: 16
                        Section { symbol: "calendar"; label: "Clases de hoy"; caption: String(dash.today.length) }
                        Empty { visible: !dash.today.length; label: "No tienes clases en el horario de hoy." }
                        Repeater {
                            model: dash.today.slice(0,5)
                            ColumnLayout { required property var modelData; Layout.fillWidth: true; spacing: 7; ScheduleRow { slot: modelData; Layout.fillWidth: true } Separator {} }
                        }
                        JButton { text: "Ver horario completo"; Layout.alignment: Qt.AlignRight; onClicked: navigate("Horario") }
                    }
                    Card {
                        Layout.fillWidth: true; inset: 16
                        Section { symbol: "check"; label: "Tareas"; caption: "de tus clases" }
                        Empty { visible: !dash.pending.length; label: "No tienes entregas ni exámenes pendientes." }
                        Repeater { model: dash.pending.slice(0,2); TaskRow { required property var modelData; item: modelData; compact: true; Layout.fillWidth: true } }
                        JButton { text: "Ver pendientes"; Layout.alignment: Qt.AlignRight; onClicked: navigate("Tareas") }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true; spacing: 9
                JButton { text: rec.active ? "Ver grabación" : "Graba una clase"; enabled: rec.active || win.canStart; symbol: "mic"; Layout.fillWidth: true; onClicked: { if(rec.active) navigate("Grabaciones"); else beginRecording() } }
                JButton { text: "Resume apuntes"; symbol: "doc"; Layout.fillWidth: true; onClicked: navigate("Clases") }
                JButton { text: "Añade tu horario"; symbol: "calendar"; Layout.fillWidth: true; onClicked: navigate("Horario") }
                JButton { text: "GitHub"; symbol: "github"; Layout.fillWidth: true; onClicked: Qt.openUrlExternally("https://github.com/ganxxhy/class-transcripter") }
            }
            Card {
                Layout.fillWidth: true
                Section { symbol: "book"; label: "Últimas clases"; caption: dash.readyCount+" resúmenes" }
                Empty { visible: !dash.classes.length; label: "Tus grabaciones y apuntes aparecerán aquí cuando grabes una clase." }
                Repeater { model: dash.classes.slice(0,3); ClassRow { required property var modelData; item: modelData; Layout.fillWidth: true } }
            }
        }
    }

    Component {
        id: recordingPage
        ColumnLayout {
            spacing: 15
            PageTitle { label: "Grabaciones"; description: "Graba y transcribe tus clases en tu ordenador. Puedes navegar por Estudio mientras escucha." }
            Card {
                Layout.fillWidth: true
                RowLayout {
                    Layout.fillWidth: true
                    Section { symbol: "mic"; label: "Grabadora"; Layout.fillWidth: true }
                    Pill { label: win.recordingLabel; tint: win.activelyRecording ? "#E5484D" : win.waitingSchedule ? "#E0560F" : win.statusTint(label) }
                }
                Head { text: rec.subject || (win.waitingSchedule ? "Escucha automática activada" : "Sin clase activa"); Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter }
                Label { text: clock(rec.seconds); font.family: monoFont; font.pixelSize: 43; font.weight: Font.DemiBold; color: win.activelyRecording ? win.recordColor : win.ink; Layout.alignment: Qt.AlignHCenter }
                Wave { level: backend.audioLevel; listening: rec.active }
                RowLayout {
                    Layout.fillWidth: true; spacing: 12
                    Small { text: "Nivel de entrada" }
                    Small { visible: rec.active && (rec.meterIntervalMs||0)>100; text: "Medidor estándar"; color: win.warningColor }
                    ProgressBar { id: meter; from: 0; to: 1; value: backend.audioLevel; Layout.fillWidth: true; implicitHeight: 8; padding: 0; Accessible.name: "Nivel de entrada"
                        background: Rectangle { color: win.line; radius: 4 }
                        contentItem: Item { clip: true; Rectangle { width: meter.visualPosition*parent.width; height: parent.height; radius: 4; color: win.teal; Behavior on width { NumberAnimation { duration: 48; easing.type: Easing.Linear } } } }
                    }
                }
                Body { text: rec.loading ? win.preparationLabel + " · Podrás grabar cuando termine." : !rec.modelReady && !rec.active ? "No hay un modelo de voz listo. Consulta el registro o reintenta la carga." : rec.status; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; color: win.mute }
                BusyIndicator { running: rec.loading; visible: running; Layout.alignment: Qt.AlignHCenter; Layout.preferredWidth: 30; Layout.preferredHeight: 30; palette.dark: win.blue }
                ColumnLayout {
                    visible: !!rec.loading; Layout.fillWidth: true; spacing: 5
                    Small { text: win.modelPreparation.text || "Preparando Whisper…"; Layout.fillWidth: true }
                    ProgressBar {
                        Layout.fillWidth: true; from: 0; to: 100
                        indeterminate: typeof win.modelPreparation.percent !== "number"
                        value: indeterminate ? 0 : win.modelPreparation.percent
                        Accessible.name: "Progreso del archivo del modelo"
                    }
                    Small { visible: typeof win.modelPreparation.percent === "number"; text: visible ? win.modelPreparation.percent + " % del archivo" : ""; Layout.fillWidth: true }
                }
                JButton { text: "Reintentar carga del modelo"; visible: !rec.loading && !rec.modelReady && !rec.active && !rec.draining; enabled: !backend.busy; Layout.alignment: Qt.AlignHCenter; onClicked: backend.retryModel() }
                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    JButton { primary: !rec.active; danger: rec.active; text: rec.active ? (win.waitingSchedule ? "Desactivar automático" : "Detener escucha") : "Grabar ahora"; enabled: !backend.busy && (rec.active || win.canStart); onClicked: { if(rec.active) stopDialog.open(); else beginRecording() } }
                    JButton { text: "Cambiar asignatura"; enabled: !backend.busy && rec.active && dash.subjects.length>0; onClicked: { modeDialog.changing=true; recordSubject.currentIndex=0; modeDialog.open() } }
                }
                Separator {}
                RowLayout {
                    Layout.fillWidth: true; spacing: 12
                    ColumnLayout { Layout.fillWidth: true; spacing: 3
                        Body { text: "Escucha automática según horario"; font.weight: Font.DemiBold }
                        Small { text: dash.schedule.length ? "Estudio escucha en segundo plano y guarda solo las clases programadas." : "Añade franjas al horario para activar este modo."; Layout.fillWidth: true }
                    }
                    JButton { text: rec.active && rec.mode==="auto" ? "Desactivar" : dash.schedule.length ? "Activar automático" : "Configurar horario"; enabled: !backend.busy && (rec.active && rec.mode==="auto" || !rec.active && (!dash.schedule.length || win.canStart)); onClicked: { if(rec.active) stopDialog.open(); else if(!dash.schedule.length) navigate("Horario"); else autoDialog.open() } }
                }
                Separator {}
                AutoSummaryControl {}
                Small { text: "El comportamiento al cerrar se configura en Ajustes. Para detener la escucha y salir, usa Ctrl+Q o el menú de la bandeja."; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter }
            }
            Card {
                Layout.fillWidth: true
                Section { symbol: "settings"; label: "Entrada de audio" }
                RowLayout {
                    JCombo { id: micPicker; Layout.fillWidth: true; model: (cfg.microphones || [""]).map(function(x){return x || "Predeterminado del sistema"}); currentIndex: Math.max(0,idx(cfg.microphones||[""],cfg.microphone||"")); enabled: canEdit && !!cfg.microphones; onActivated: backend.selectMicrophone((cfg.microphones||[""])[currentIndex]) }
                    JButton { text: "Buscar entradas"; enabled: canEdit; onClicked: backend.refreshMicrophones() }
                    JButton { text: "Probar micrófono"; enabled: canEdit; onClicked: backend.testMicrophone() }
                }
            }
            Card {
                Layout.fillWidth: true
                RowLayout {
                    Layout.fillWidth: true
                    Section { symbol: "doc"; label: "Transcripción en directo"; Layout.fillWidth: true }
                    Pill { visible: win.transcriptRunning; label: rec.recording ? "En curso" : "Transcribiendo"; tint: win.statusTint(label) }
                }
                Small { visible: win.transcriptRunning; text: rec.recording ? "Capturando audio. El texto se añade al procesar cada fragmento." : "Procesando los últimos fragmentos de audio…"; Layout.fillWidth: true }
                SkeletonBlock { visible: win.transcriptRunning && !rec.lines.length; lines: 4 }
                Empty { visible: !win.transcriptRunning && !rec.lines.length; label: "La transcripción aparecerá aquí cuando Whisper procese los primeros fragmentos." }
                Repeater {
                    model: rec.lines
                    Rectangle {
                        required property var modelData; Layout.fillWidth: true; implicitHeight: liveLine.implicitHeight+18; color: win.paper; radius: 10
                        Body { id: liveLine; anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 9; text: String(modelData) }
                    }
                }
            }
        }
    }

    Component {
        id: libraryPage
        ColumnLayout {
            id: library
            spacing: 14
            property bool showingDetail: !!detail.id
            PageTitle { label: showingDetail ? (detail.title || "Clase") : win.page; description: showingDetail ? (detail.subject || "")+" · "+(detail.date || "") : "Consulta tus clases grabadas, transcripciones y apuntes." }
            Card {
                Layout.fillWidth: true; visible: !library.showingDetail
                RowLayout {
                    Layout.fillWidth: true
                    Section { symbol: "book"; label: "Asignaturas"; Layout.fillWidth: true }
                    JButton { text: "Añadir asignatura"; enabled: canEdit; onClicked: subjectDialogFor(null) }
                }
                Flow {
                    Layout.fillWidth: true; spacing: 8
                    JButton { text: "Todas"; primary: win.subjectFilter === ""; onClicked: win.subjectFilter="" }
                    Repeater { model: dash.subjects; JButton { required property var modelData; text: modelData.name; primary: win.subjectFilter===modelData.id; onClicked: win.subjectFilter=modelData.id } }
                }
                RowLayout {
                    visible: win.subjectFilter!==""; Layout.fillWidth: true
                    JButton { text: "Editar asignatura"; enabled: canEdit; onClicked: {var i=idx(dash.subjects,win.subjectFilter,"id");if(i>=0)subjectDialogFor(dash.subjects[i])} }
                    JButton { text: "Eliminar asignatura"; danger: true; enabled: canEdit; onClicked: {confirmDelete.kind="subject";confirmDelete.itemId=win.subjectFilter;confirmDelete.open()} }
                }
            }
            Card {
                visible: !library.showingDetail; Layout.fillWidth: true
                Section { symbol: "doc"; label: win.page === "Resúmenes" ? "Resúmenes y generación" : "Historial de clases"; caption: String(filteredClasses(win.page==="Resúmenes").length) }
                AutoSummaryControl {}
                JField { Layout.fillWidth: true; placeholderText: "Filtrar por título, asignatura o fecha"; text: win.query; onTextEdited: {win.query=text;search.text=text} }
                Empty { visible: filteredClasses(win.page==="Resúmenes").length===0; label: "No hay clases que coincidan con esta selección." }
                Repeater { model: filteredClasses(win.page==="Resúmenes"); ClassRow { required property var modelData; item: modelData; Layout.fillWidth: true } }
            }
            Card {
                id: classDetailCard
                visible: library.showingDetail; Layout.fillWidth: true
                property bool summaryBusy: !!detail.id && (!!detail.summaryProcessing || (backend.summarizing && backend.summaryTarget === detail.id))
                property bool transcriptBusy: !!detail.id && (!!detail.active || !!detail.transcribing)
                property string visibleText: classTabs.currentIndex===0 ? (detail.summary || "") : (detail.transcript || "")
                property bool showSkeleton: classTabs.currentIndex===0 ? classDetailCard.summaryBusy : classDetailCard.transcriptBusy && !detail.transcript
                property int segmentLimit: 80
                property string displayedId: detail.id || ""
                onDisplayedIdChanged: segmentLimit=80
                RowLayout {
                    Layout.fillWidth: true
                    JButton { text: "Volver a clases"; subtle: true; symbol: "book"; onClicked: backend.closeClass() }
                    Item { Layout.fillWidth: true }
                    Pill { label: classDetailCard.summaryBusy ? (detail.status === "En cola" ? "En cola" : "Resumiendo") : win.classStatus(detail); tint: win.statusTint(label) }
                }
                RowLayout {
                    Layout.fillWidth: true
                    JButton {
                        id: generateSummaryButton
                        objectName: "generateSummaryButton"
                        text: classDetailCard.summaryBusy ? "Generando…" : detail.summary ? "Regenerar resumen" : "Generar resumen"
                        primary: true
                        enabled: library.showingDetail && !backend.busy && !backend.summarizing && !detail.active && !detail.processing && !classDetailCard.summaryBusy && !!detail.transcript && !!cfg.localSummaries
                        onClicked: {
                            if (detail.summary) regenerate.open()
                            else backend.generateSummary(detail.id)
                        }
                    }
                    JButton { text: "Mover"; enabled: library.showingDetail && !backend.busy && !detail.active && !detail.processing && !classDetailCard.summaryBusy; onClicked: {moveDialog.classId=detail.id;movePicker.currentIndex=Math.max(0,idx(dash.subjects,detail.subjectId,"id"));moveDialog.open()} }
                    JButton { text: "Eliminar"; danger: true; subtle: true; enabled: library.showingDetail && !backend.busy && !detail.active && !detail.processing && !classDetailCard.summaryBusy; onClicked: {confirmDelete.kind="class";confirmDelete.itemId=detail.id;confirmDelete.open()} }
                    Item { Layout.fillWidth: true }
                }
                Small { text: dash.autoSummaries ? "Resúmenes automáticos activados" : "Resúmenes automáticos desactivados · Generación manual"; Layout.fillWidth: true }
                Body { text: detail.error || ""; color: win.dangerColor; visible: !!detail.error; Layout.fillWidth: true }
                RowLayout {
                    visible: !!detail.transcript && !cfg.localSummaries && !classDetailCard.summaryBusy
                    Layout.fillWidth: true
                    Small { text: "Configura un proveedor de IA para generar apuntes."; Layout.fillWidth: true }
                    JButton { text: "Configurar IA"; subtle: true; onClicked: openSettings("ai") }
                }
                TabBar { id: classTabs; objectName: "classTabs"; Layout.fillWidth: true; padding: 4; spacing: 4; background: Rectangle { color: win.paper; radius: 13 } JTab { text: "Resumen" } JTab { text: "Transcripción" } }
                RowLayout {
                    JButton { text: "Copiar"; subtle: true; enabled: !!classDetailCard.visibleText && !(classTabs.currentIndex===0 && classDetailCard.summaryBusy); onClicked: backend.copyText(classDetailCard.visibleText) }
                    JButton { text: classTabs.currentIndex===0 ? "Guardar Markdown" : "Guardar TXT"; subtle: true; enabled: !!classDetailCard.visibleText && !(classTabs.currentIndex===0 && classDetailCard.summaryBusy); onClicked: backend.exportText(classDetailCard.visibleText,classTabs.currentIndex===0?"md":"txt") }
                    JButton { text: "PDF"; subtle: true; enabled: !!classDetailCard.visibleText && !(classTabs.currentIndex===0 && classDetailCard.summaryBusy); onClicked: backend.exportPdf(classDetailCard.visibleText,classTabs.currentIndex===0) }
                }
                Small { visible: classDetailCard.transcriptBusy && classTabs.currentIndex===1; text: detail.active ? "Capturando y transcribiendo. El texto se actualiza al procesar cada fragmento." : "Transcribiendo los últimos fragmentos…"; color: win.warningColor; Layout.fillWidth: true }
                Small { visible: classDetailCard.showSkeleton && classTabs.currentIndex===0; text: detail.status==="En cola" ? "El resumen está en cola…" : "Generando los apuntes de la clase…"; color: win.warningColor; Layout.fillWidth: true }
                SkeletonBlock { objectName: "classSkeleton"; visible: classDetailCard.showSkeleton; lines: classTabs.currentIndex===0 ? 6 : 4 }
                Empty { visible: !classDetailCard.showSkeleton && !classDetailCard.visibleText; label: classTabs.currentIndex===0 ? (classDetailCard.transcriptBusy ? "El resumen estará disponible después de la transcripción." : "Esta clase aún no tiene resumen.") : "No hay texto transcrito." }
                TextArea {
                    id: summaryReader
                    objectName: "summaryReader"
                    visible: classTabs.currentIndex===0 && !classDetailCard.summaryBusy && !!detail.summary
                    Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.preferredWidth: 1
                    readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap
                    textFormat: TextEdit.RichText
                    text: (detail.summaryHtml||"").replace(/color:#0D2340/g,"color:"+String(win.ink)).replace(/color:#2563EB/g,"color:"+String(win.blue))
                    color: win.ink; font.family: uiFont; font.pixelSize: 15; padding: 18
                    selectionColor: win.selectedColor; selectedTextColor: win.ink
                    background: Rectangle { color: win.paper; radius: 13 }
                }
                Repeater {
                    model: classTabs.currentIndex===1 && library.showingDetail ? (detail.segments || []).slice(0,classDetailCard.segmentLimit) : []
                    Rectangle {
                        required property var modelData
                        Layout.fillWidth: true; radius: 13; color: win.paper
                        implicitHeight: segmentColumn.implicitHeight+24
                        ColumnLayout {
                            id: segmentColumn; anchors.fill: parent; anchors.margins: 12; spacing: 4
                            Small { text: modelData.time; font.family: monoFont; color: win.mute; Layout.fillWidth: true }
                            TextArea { objectName: "segmentText"; Layout.fillWidth: true; Layout.minimumWidth: 0; Layout.preferredWidth: 1; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText; text: modelData.text; color: win.ink; font.pixelSize: 15; padding: 0; background: null; selectionColor: win.selectedColor; selectedTextColor: win.ink }
                        }
                    }
                }
                JButton { text: "Mostrar más fragmentos"; visible: classTabs.currentIndex===1 && (detail.segments||[]).length>classDetailCard.segmentLimit; Layout.alignment: Qt.AlignHCenter; onClicked: classDetailCard.segmentLimit+=80 }
            }
        }
    }

    Component {
        id: schedulePage
        ColumnLayout {
            id: scheduleRoot
            spacing: 15
            property int startHour: {
                var h=8
                for(var i=0;i<dash.schedule.length;i++)h=Math.min(h,Math.floor(dash.schedule[i].startMin/60))
                return h
            }
            property int endHour: {
                var h=20
                for(var i=0;i<dash.schedule.length;i++)h=Math.max(h,Math.ceil(dash.schedule[i].endMin/60))
                return h
            }
            property int hourHeight: 40
            property int selectedDay: dash.todayIndex
            function forDay(d) { return dash.schedule.filter(function(x){return x.dayIndex===d}) }
            PageTitle { label: "Horario"; description: "Organiza tu semana. La grabación automática sigue estas franjas." }
            Card {
                Layout.fillWidth: true; inset: 14
                RowLayout {
                    Layout.fillWidth: true
                    Section { symbol: "calendar"; label: "Semana habitual"; Layout.fillWidth: true }
                    JButton { text: "Importar JSON"; enabled: canEdit; onClicked: importDialog.open() }
                    JButton { text: "Añadir clase"; primary: true; enabled: canEdit; onClicked: scheduleDialogFor(null) }
                }
                Small { text: "Pulsa una franja para editarla, o haz clic derecho para ver sus acciones. Pulsa un hueco libre para añadir una clase."; Layout.fillWidth: true }
                RowLayout {
                    Layout.fillWidth: true; spacing: 3
                    Item { Layout.preferredWidth: 48; height: 30 }
                    Repeater {
                        model: 7
                        Rectangle {
                            required property int index; Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 32; radius: 8
                            color: index===dash.todayIndex ? win.selectedColor : win.paper
                            Label { anchors.centerIn: parent; text: win.dayNames[index].slice(0,3); color: win.ink; font.weight: Font.DemiBold; font.pixelSize: 12 }
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true; spacing: 3
                    Item {
                        Layout.preferredWidth: 48; Layout.preferredHeight: (scheduleRoot.endHour-scheduleRoot.startHour)*scheduleRoot.hourHeight
                        Repeater {
                            model: scheduleRoot.endHour-scheduleRoot.startHour
                            Label { required property int index; y: index*scheduleRoot.hourHeight+4; text: ("0"+(scheduleRoot.startHour+index)).slice(-2)+":00"; color: win.mute; font.family: monoFont; font.pixelSize: 11 }
                        }
                    }
                    Repeater {
                        model: 7
                        Rectangle {
                            id: dayColumn
                            required property int index
                            Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.preferredHeight: (scheduleRoot.endHour-scheduleRoot.startHour)*scheduleRoot.hourHeight
                            color: index===dash.todayIndex ? win.blend(win.paper,win.accent,.09) : win.paper; radius: 7; clip: true
                            Repeater {
                                model: scheduleRoot.endHour-scheduleRoot.startHour
                                Rectangle { required property int index; width: dayColumn.width; height: 1; y: index*scheduleRoot.hourHeight; color: win.line }
                            }
                            MouseArea { anchors.fill: parent; enabled: canEdit; cursorShape: Qt.PointingHandCursor; onClicked: function(mouse) {
                                if(!dash.subjects.length) {subjectDialogFor(null);return}
                                scheduleDialogFor(null); slotDay.currentIndex=dayColumn.index
                                var min=Math.min(23*60,Math.max(0,scheduleRoot.startHour*60+Math.floor(mouse.y/scheduleRoot.hourHeight)*60))
                                slotStart.text=("0"+Math.floor(min/60)).slice(-2)+":00"; slotEnd.text=min===1380?"23:59":("0"+Math.floor((min+60)/60)).slice(-2)+":00"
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
                                    background: Rectangle { radius: 6; color: win.blend(win.surface,Qt.color(slotButton.modelData.color),win.darkTheme ? .23 : .18); border.color: slotButton.visualFocus ? win.blue : "transparent"; border.width: slotButton.visualFocus ? 2 : 0; Rectangle { anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom; width: 3; radius: 2; color: slotButton.modelData.color } }
                                    contentItem: Label { text: slotButton.modelData.subject; color: win.ink; font.pixelSize: 11; font.weight: Font.DemiBold; elide: Text.ElideRight; wrapMode: Text.Wrap; maximumLineCount: 2; verticalAlignment: Text.AlignVCenter }
                                    onClicked: {scheduleRoot.selectedDay=dayColumn.index; if(canEdit) scheduleDialogFor(modelData); else slotMenu.popup()}
                                    TapHandler { acceptedButtons: Qt.RightButton; onTapped: slotMenu.popup() }
                                    JMenu { id: slotMenu
                                        JMenuItem { text: rec.active ? "Cambiar a esta asignatura" : "Grabar esta asignatura"; enabled: !backend.busy && (rec.active || win.canStart); onTriggered: startForSubject(slotButton.modelData.subjectId) }
                                        JMenuItem { text: "Editar franja"; enabled: canEdit; onTriggered: scheduleDialogFor(slotButton.modelData) }
                                        JMenuItem { text: "Eliminar franja"; enabled: canEdit; onTriggered: {confirmDelete.kind="slot";confirmDelete.slotIndex=slotButton.modelData.index;confirmDelete.open()} }
                                    }
                                    ToolTip.visible: hovered
                                    ToolTip.text: modelData.subject+" · "+modelData.start+"–"+modelData.end+(modelData.room?" · "+modelData.room:"")
                                }
                            }
                            Rectangle { visible: dayColumn.index===dash.todayIndex && dash.nowMin>=scheduleRoot.startHour*60 && dash.nowMin<scheduleRoot.endHour*60; x: 0; width: dayColumn.width; height: 2; color: win.sun; y: (dash.nowMin-scheduleRoot.startHour*60)/60*scheduleRoot.hourHeight }
                        }
                    }
                }
            }
            Card {
                Layout.fillWidth: true
                RowLayout {
                    Layout.fillWidth: true
                    Section { symbol: "calendar"; label: "Franjas de clase"; Layout.fillWidth: true }
                    JCombo { model: win.dayNames; currentIndex: scheduleRoot.selectedDay; onActivated: scheduleRoot.selectedDay=currentIndex }
                }
                Empty { visible: !scheduleRoot.forDay(scheduleRoot.selectedDay).length; label: "No hay clases programadas para este día." }
                Repeater {
                    model: scheduleRoot.forDay(scheduleRoot.selectedDay)
                    RowLayout {
                        required property var modelData; Layout.fillWidth: true
                        ScheduleRow { slot: modelData; Layout.fillWidth: true }
                        JButton { text: "Editar"; enabled: canEdit; onClicked: scheduleDialogFor(modelData) }
                        JButton { text: "Quitar"; danger: true; enabled: canEdit; onClicked: {confirmDelete.kind="slot";confirmDelete.slotIndex=modelData.index;confirmDelete.open()} }
                    }
                }
            }
            Card {
                Layout.fillWidth: true
                RowLayout {
                    Layout.fillWidth: true
                    Section { symbol: "book"; label: "Asignaturas"; Layout.fillWidth: true }
                    JButton { text: "Añadir"; enabled: canEdit; onClicked: subjectDialogFor(null) }
                }
                Empty { visible: !dash.subjects.length; label: "Crea una asignatura para empezar a organizar tu horario." }
                Repeater {
                    model: dash.subjects
                    RowLayout {
                        required property var modelData; Layout.fillWidth: true
                        Rectangle { width: 11; height: 11; radius: 5; color: modelData.color }
                        Body { text: modelData.name; Layout.fillWidth: true }
                        JButton { text: "Editar"; enabled: canEdit; onClicked: subjectDialogFor(modelData) }
                        JButton { text: "Quitar"; danger: true; enabled: canEdit; onClicked: {confirmDelete.kind="subject";confirmDelete.itemId=modelData.id;confirmDelete.open()} }
                    }
                }
            }
        }
    }

    Component {
        id: taskPage
        ColumnLayout {
            id: taskRoot
            spacing: 15
            property bool exams: win.page === "Exámenes"
            property bool showDone: false
            property var items: filteredTasks(exams).filter(function(x){return taskRoot.showDone || !x.done})
            PageTitle { label: win.page; description: exams ? "Exámenes y pruebas detectados en los resúmenes de tus clases." : "Entregas, trabajos, fechas y avisos extraídos de tus clases." }
            Card {
                Layout.fillWidth: true
                RowLayout {
                    Layout.fillWidth: true
                    Section { symbol: exams?"check":"list"; label: exams?"Próximos exámenes y avisos":"Tus pendientes"; Layout.fillWidth: true }
                    JCheck { text: "Mostrar completados"; checked: taskRoot.showDone; onToggled: taskRoot.showDone=checked }
                }
                Empty { visible: !taskRoot.items.length; label: "No hay elementos en esta selección. Estudio los extraerá cuando generes resúmenes." }
                Repeater {
                    model: taskRoot.items
                    ColumnLayout { required property var modelData; Layout.fillWidth: true; TaskRow { item: modelData; Layout.fillWidth: true } Separator {} }
                }
            }
        }
    }

    Component {
        id: statsPage
        ColumnLayout {
            id: statsRoot
            spacing: 15
            property real maxSeconds: {
                var m=1
                for(var i=0;i<dash.stats.length;i++)m=Math.max(m,dash.stats[i].seconds)
                return m
            }
            PageTitle { label: "Estadísticas"; description: "Actividad de tu archivo local. La duración se calcula a partir de los segmentos transcritos." }
            RowLayout {
                Layout.fillWidth: true; spacing: 12
                Card { Layout.fillWidth: true; Layout.preferredWidth: 1; Small { text: "Clases registradas" } Head { text: String(dash.classes.length); font.pixelSize: 34 } }
                Card { Layout.fillWidth: true; Layout.preferredWidth: 1; Small { text: "Duración transcrita" } Head { text: dash.totalDuration; font.pixelSize: 27 } }
                Card { Layout.fillWidth: true; Layout.preferredWidth: 1; Small { text: "Resúmenes listos" } Head { text: String(dash.readyCount); font.pixelSize: 34 } }
            }
            Card {
                Layout.fillWidth: true
                Section { symbol: "chart"; label: "Últimas siete semanas"; caption: "Esta semana · "+dash.weekDuration }
                RowLayout {
                    Layout.fillWidth: true; spacing: 12
                    Repeater {
                        model: dash.stats
                        ColumnLayout {
                            id: barColumn
                            required property var modelData; required property int index
                            Layout.fillWidth: true; Layout.preferredWidth: 1; spacing: 7
                            Small { text: barColumn.modelData.duration; Layout.alignment: Qt.AlignHCenter; font.pixelSize: 11 }
                            Rectangle {
                                Layout.fillWidth: true; Layout.preferredHeight: 165; radius: 9; color: win.paper
                                Rectangle { anchors.bottom: parent.bottom; anchors.horizontalCenter: parent.horizontalCenter; width: parent.width*.66; height: barColumn.modelData.seconds ? Math.max(4,parent.height*barColumn.modelData.seconds/statsRoot.maxSeconds) : 0; radius: 6; color: barColumn.index===6?win.accent:win.blend(win.surface,win.accent,.35) }
                            }
                            Small { text: barColumn.modelData.label; Layout.alignment: Qt.AlignHCenter }
                        }
                    }
                }
            }
        }
    }

    Component {
        id: settingsPage
        ColumnLayout {
            id: prefs
            spacing: 15
            property bool loaded: false
            property var options: [{label:"Sin resúmenes locales / panel de Claude",provider:"claude",mode:"account"},{label:"ChatGPT · cuenta",provider:"chatgpt",mode:"account"},{label:"Claude API",provider:"claude",mode:"api"},{label:"Gemini API",provider:"gemini",mode:"api"},{label:"Servidor compatible con OpenAI",provider:"openai",mode:"api"}]
            property var chosen: options[Math.max(0,providerPicker.currentIndex)]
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
                providerPicker.currentIndex=cfg.provider==="chatgpt"?1:cfg.provider==="gemini"?3:cfg.provider==="openai"?4:cfg.mode==="cuenta"||!cfg.localSummaries?0:2
                providerModel.text=selectedModel(); endpoint.text=cfg.baseUrl||""; hubUrl.text=cfg.hubUrl||""
                loaded=true
            }
            Component.onCompleted: initializeFields()
            Connections { target: backend; function onSettingsChanged() {if(!prefs.loaded)prefs.initializeFields()} }
            PageTitle { label: "Ajustes"; description: "Personaliza Estudio sin salir de la aplicación." }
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
                JField { id: profileName; placeholderText: "Tu nombre"; Layout.fillWidth: true; enabled: canEdit }
                Body { text: "Estudios"; font.weight: Font.DemiBold }
                JField { id: profileStudies; placeholderText: "Grado, curso…"; Layout.fillWidth: true; enabled: canEdit }
                JButton { text: "Guardar perfil"; enabled: canEdit; onClicked: backend.saveProfile(profileName.text,profileStudies.text) }
            }
            Card {
                id: appearanceCard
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
                    Layout.fillWidth: true
                    ColumnLayout { Layout.fillWidth: true; Small { text: "Antes de clase" } JSpin { id: startMargin; from:0; to:120; editable:true; Layout.fillWidth:true; enabled: canEdit && !rec.loading } }
                    ColumnLayout { Layout.fillWidth: true; Small { text: "Descanso" } JSpin { id: breakMargin; from:0; to:120; editable:true; Layout.fillWidth:true; enabled: canEdit && !rec.loading } }
                    ColumnLayout { Layout.fillWidth: true; Small { text: "Después de clase" } JSpin { id: endMargin; from:0; to:120; editable:true; Layout.fillWidth:true; enabled: canEdit && !rec.loading } }
                }
                Small { text: "Los cambios de modelo y dispositivo se aplican al reiniciar Estudio."; Layout.fillWidth: true }
                JButton { text: "Guardar ajustes de grabación"; primary: true; enabled: canEdit && !rec.loading && prefs.loaded && devicePicker.currentIndex>=0; onClicked: backend.saveRecordingSettings(voiceModel.currentText,devicePicker.currentValue,saveAudio.checked,startMargin.value,breakMargin.value,endMargin.value) }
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
                JButton { text: "Guardar ajustes de proveedor"; primary: true; enabled: canEdit && !win.summaryRunning; onClicked: {backend.saveProvider(prefs.chosen.provider,prefs.chosen.mode,providerModel.text,endpoint.text,apiKey.text);apiKey.text=""} }
                Separator {}
                Body { text: "Panel externo de Claude (opcional)"; font.weight: Font.DemiBold }
                RowLayout {
                    JField { id: hubUrl; placeholderText: "https://…"; Layout.fillWidth: true; enabled: canEdit }
                    JButton { text: "Guardar enlace"; enabled: canEdit; onClicked: backend.saveHubUrl(hubUrl.text) }
                    JButton { text: "Abrir"; enabled: !!cfg.hubUrl; onClicked: Qt.openUrlExternally(cfg.hubUrl) }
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
                Small { Layout.fillWidth: true; visible: !win.desktopPrefs.loginSupported; text: "No se puede configurar el inicio automático en este sistema." }
                Separator {}
                RowLayout {
                    JButton { text: "Buscar actualizaciones"; enabled: !backend.busy; onClicked: backend.checkUpdates() }
                    JButton { text: "GitHub"; symbol: "github"; onClicked: Qt.openUrlExternally("https://github.com/ganxxhy/class-transcripter") }
                    JButton { text: "Salir de Estudio"; danger: true; onClicked: quitDialog.open() }
                }
            }
            Card {
                id: notificationCard
                Layout.fillWidth: true
                Section { symbol: "settings"; label: "Notificaciones" }
                DesktopSwitch { preference: "notifications"; text: "Activar notificaciones del sistema"; checked: !!win.desktopPrefs.notifications; enabled: !backend.busy }
                Small { Layout.fillWidth: true; text: !win.desktopPrefs.notificationChecked ? "La disponibilidad depende del servicio de notificaciones del escritorio." : win.desktopPrefs.notificationAvailable ? "Servicio de notificaciones disponible." : "No se ha podido contactar con el servicio de notificaciones. Los avisos internos y el registro siguen disponibles." }
                Repeater {
                    model: [{key:"recording",label:"Inicio y fin de grabación"},{key:"transcription",label:"Transcripciones completadas"},{key:"summary",label:"Resúmenes disponibles"},{key:"upcoming",label:"Próximas clases (5 minutos antes)"},{key:"error",label:"Errores importantes"},{key:"warning",label:"Advertencias técnicas"},{key:"update",label:"Actualizaciones disponibles"}]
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
        ColumnLayout {
            id: logRoot
            spacing: 15
            property string filter: "all"
            property string selected: ""
            property string selectedLevel: "info"
            property var entries: (rec.logEntries||[]).filter(function(e){return logRoot.filter==="all" || e.level===logRoot.filter})
            function report(entry) {
                var draft=backend.reportDraft(entry)
                if (!draft.title) return
                issueTitle.text=draft.title; issueBody.text=draft.body; reportDialog.open()
            }
            PageTitle { label: "Registro"; description: "Actividad reciente del motor local de grabación y transcripción." }
            Card {
                Layout.fillWidth: true
                RowLayout {
                    Layout.fillWidth: true
                    Section { symbol: "log"; label: "Actividad de esta sesión"; Layout.fillWidth: true }
                    JButton { text: "Copiar registro"; subtle: true; enabled: !!rec.logs.length; onClicked: backend.copyText(rec.logs.join("\n")) }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Repeater { model: [{label:"Todo",value:"all"},{label:"Errores",value:"error"},{label:"Warnings",value:"warning"}]; JButton { required property var modelData; text: modelData.label; primary: logRoot.filter===modelData.value; onClicked: {logRoot.filter=modelData.value;logRoot.selected=""} } }
                    Item { Layout.fillWidth: true }
                    JButton { text: "Copiar selección"; subtle: true; enabled: !!logRoot.selected; onClicked: backend.copyText(logRoot.selected) }
                    JButton { text: logRoot.selectedLevel==="warning" ? "Reportar warning" : "Reportar error"; enabled: !!logRoot.selected && logRoot.selectedLevel!=="info"; symbol: "github"; onClicked: logRoot.report(logRoot.selected) }
                }
                Empty { visible: !logRoot.entries.length; label: "No hay mensajes de este tipo." }
                Repeater {
                    model: logRoot.entries
                    Rectangle {
                        id: logRow
                        required property var modelData
                        property bool selected: logRoot.selected===modelData.text
                        property color severity: modelData.level==="error" ? win.dangerColor : modelData.level==="warning" ? win.warningColor : win.mute
                        Layout.fillWidth: true; radius: 9; implicitHeight: logLine.implicitHeight+20
                        color: selected ? win.selectedColor : modelData.level==="info" ? win.paper : win.blend(win.surface,severity,.09)
                        RowLayout {
                            id: logLine; anchors.fill: parent; anchors.margins: 10; spacing: 10
                            Rectangle { width: 4; Layout.fillHeight: true; radius: 2; color: logRow.severity; visible: logRow.modelData.level!=="info" }
                            Body { text: logRow.modelData.level==="error" ? "ERROR" : logRow.modelData.level==="warning" ? "WARN" : "INFO"; color: logRow.severity; font.family: monoFont; font.pixelSize: 11; Layout.preferredWidth: 48 }
                            Body { text: logRow.modelData.text; color: logRow.modelData.level==="info" ? win.ink : logRow.severity; font.family: monoFont; font.pixelSize: 12; Layout.fillWidth: true }
                        }
                        MouseArea { anchors.fill: parent; acceptedButtons: Qt.LeftButton | Qt.RightButton; cursorShape: Qt.PointingHandCursor; onClicked: function(mouse) { logRoot.selected=logRow.modelData.text; logRoot.selectedLevel=logRow.modelData.level; if (mouse.button===Qt.RightButton) logMenu.popup() } }
                        JMenu { id: logMenu
                            JMenuItem { text: "Copiar mensaje"; onTriggered: backend.copyText(logRow.modelData.text) }
                            JMenuItem { text: logRow.modelData.level==="warning" ? "Reportar warning" : "Reportar error"; enabled: logRow.modelData.level!=="info"; onTriggered: logRoot.report(logRow.modelData.text) }
                        }
                    }
                }
            }
        }
    }

    JDialog {
        id: reportDialog
        title: "Preparar incidencia en GitHub"
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(650,win.width-40)
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: ColumnLayout {
            spacing: 10
            Body { text: "Revisa y modifica el texto antes de abrir GitHub. Se ha intentado ocultar información privada, pero comprueba el mensaje. No se publicará nada automáticamente."; Layout.fillWidth: true }
            JField { id: issueTitle; Layout.fillWidth: true; maximumLength: 180 }
            ScrollView { Layout.fillWidth: true; Layout.preferredHeight: 290; JArea { id: issueBody; textFormat: TextEdit.PlainText; wrapMode: TextEdit.Wrap; font.family: monoFont } }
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
        id: welcomeDialog
        title: "Te damos la bienvenida a Estudio"
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(640,win.width-40)
        standardButtons: Dialog.Ok
        contentItem: ColumnLayout {
            spacing: 10
            Body { text: "Configura tu perfil, las asignaturas y el horario, selecciona el micrófono y, si quieres, conecta un proveedor de IA. Puedes hacerlo desde la misma ventana."; Layout.fillWidth: true }
            Body { text: "Antes de grabar, asegúrate de contar con permiso del profesorado y cumplir las normas de tu universidad. El audio se procesa localmente. Los resúmenes automáticos están desactivados de forma predeterminada."; Layout.fillWidth: true }
            JButton { text: "Configurar perfil"; primary: true; Layout.fillWidth: true; onClicked: { welcomeDialog.close(); win.openSettings("profile") } }
            JButton { text: "Configurar asignaturas y horario"; Layout.fillWidth: true; onClicked: { welcomeDialog.close(); win.navigate("Horario") } }
            JButton { text: "Elegir micrófono"; Layout.fillWidth: true; onClicked: { welcomeDialog.close(); win.navigate("Grabaciones") } }
            JButton { text: "Configurar proveedor de IA"; Layout.fillWidth: true; onClicked: { welcomeDialog.close(); win.openSettings("ai") } }
        }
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
        function onUpdateOffer(version) { updateOfferDialog.availableVersion=version; updateOfferDialog.open() }
        function onCloseConfirmationRequested() { if (win.desktopPrefs.close === "ask") closeChoiceDialog.open(); else quitDialog.open() }
        function onAutoPermissionRequested() { if (win.canStart && !recordingPermission.opened && !modeDialog.opened && !subjectEdit.opened && !autoDialog.opened) autoDialog.open() }
        function onMessage(text,error) {toastText.text=text;toast.color=error?"#992C39":"#0D2340";toast.visible=true;toastTimer.restart()}
    }
}
