import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Effects
import "controls" as Shared
import "setup_widgets" as SetupWidgets
import "setup_pages" as SetupPages

ApplicationWindow {
    id: win
    property int modalDepth: 0
    readonly property bool modalBlur: modalDepth > 0
    objectName: "setupWindow"
    visible: true
    width: 1080; height: 740
    minimumWidth: 850; minimumHeight: 610
    title: "Estudio · Configuración inicial"
    font.family: uiFont
    font.pixelSize: 14
    color: theme.sidebar
    property var theme: setup.appearance
    property var form: setup.state
    property var solar: setup.sky
    property bool darkTheme: !!theme.dark
    // Resolve the asset at the window boundary, not at an inline component call site.
    readonly property url cardShadowSource: Qt.resolvedUrl(darkTheme ? "assets/card-shadow-dark.png" : "assets/card-shadow-light.png")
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
    property color dangerColor: theme.danger
    property color selectedColor: theme.selected
    palette.window: win.sidebar
    palette.windowText: win.ink
    palette.base: win.surface
    palette.text: win.ink
    palette.button: win.secondaryColor
    palette.buttonText: win.ink
    palette.highlight: win.accent
    palette.highlightedText: win.accentForeground
    palette.placeholderText: win.mute
    function blend(a,b,t) { return Qt.rgba(a.r+(b.r-a.r)*t,a.g+(b.g-a.g)*t,a.b+(b.b-a.b)*t,1) }
    function indexOf(items, value, key) {
        if (!items) return -1
        for (var i=0;i<items.length;i++) if ((key ? items[i][key] : items[i]) == value) return i
        return -1
    }
    property var dayNames: ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    property var dayKeys: ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
    property var icons: ["sun", "book", "calendar", "mic", "cpu", "doc", "sun", "settings", "check"]
    property var descriptions: ["Todo lo que necesitas para aprovechar tus clases.", "Tu nombre, tus estudios y una foto opcional.", "Organiza tu semana y añade tus asignaturas.", "Elige tu entrada de audio y comprueba el sonido.", "Prepara Whisper y aprovecha el hardware de tu equipo.", "Decide cómo quieres generar tus apuntes.", "Elige cómo se verá Estudio durante el día.", "Configura cómo se comportará Estudio en tu escritorio.", "Revisa tus preferencias y empieza a utilizar Estudio."]
    property bool confirmedClose: false
    onClosing: function(event) {
        if (!confirmedClose) { event.accepted = false; exitConfirm.open(); return }
        event.accepted = setup.cancel()
        confirmedClose = false
    }
    readonly property var cardPreview: win.form.step === 6 && pageLoader.item ? pageLoader.item.cardPreview : null
    readonly property int cardSpacing: cardPreview ? cardPreview.previewSpacing : (win.form.cardSpacing || 20)
    readonly property real effectiveCardOpacity: cardPreview ? cardPreview.previewOpacity : (win.theme.cardOpacity || 87)/100
    function editSubject(subject) {
        subjectEdit.sid=subject ? subject.id : ""
        subjectName.text=subject ? subject.name : ""
        subjectEdit.chosenColor=subject ? subject.color : form.colors[form.subjects.length%form.colors.length]
        subjectEdit.open()
    }
    function editSlot(slot, day, hour) {
        if (!form.subjects.length) { editSubject(null); return }
        slotEdit.slotIndex=slot ? slot.index : -1
        slotDay.currentIndex=slot ? slot.dayIndex : day === undefined ? form.todayIndex : day
        slotSubject.currentIndex=slot ? Math.max(0,indexOf(form.subjects,slot.subjectId,"id")) : 0
        var h=hour === undefined ? 9 : hour
        slotStart.text=slot ? slot.start : ("0"+h).slice(-2)+":00"
        slotEnd.text=slot ? slot.end : h===23 ? "23:59" : ("0"+(h+1)).slice(-2)+":00"
        slotRoom.text=slot ? slot.room : ""
        slotEdit.open()
    }
    function requestSchedulePrompt() { schedulePromptDialog.open() }
    function requestScheduleImport() { importDialog.open() }
    function requestLocation() { locationConfirm.open() }
    function requestAcceleration(kind) { accelerationConfirm.kind=kind; accelerationConfirm.open() }
    component JIcon : Shared.JIcon { themeWindow: win }
    component Small : Shared.Small { themeWindow: win }
    component Body : Shared.Body { themeWindow: win }
    component Head : Shared.Head { themeWindow: win; headingFont: displayFont }
    component JButton : SetupWidgets.JButton { themeWindow: win; buttonFont: uiFont }
    component JField : Shared.JField { themeWindow: win }
    component JArea : Shared.JArea { themeWindow: win }
    component JCheck : Shared.JCheck { themeWindow: win }
    component DesktopSwitch : SetupWidgets.DesktopSwitch { themeWindow: win; setupBackend: setup }
    component JCombo : Shared.JCombo { themeWindow: win }
    component JSpin : Shared.JSpin { themeWindow: win }
    component AdvancedOptions : SetupWidgets.AdvancedOptions { themeWindow: win }
    component SkeletonBlock : Shared.SkeletonBlock { themeWindow: win }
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
        Overlay.modal: Rectangle { color: win.darkTheme ? "#99152237" : "#99F0F5FC" }
        Component.onCompleted: {
            var ok = standardButton(Dialog.Ok); if (ok) ok.text = "Aceptar"
            var save = standardButton(Dialog.Save); if (save) save.text = "Guardar"
            var cancel = standardButton(Dialog.Cancel); if (cancel) cancel.text = "Cancelar"
        }
    }
    component SoftShadow : SetupWidgets.SoftShadow { themeWindow: win }
    component Card : SetupWidgets.Card { themeWindow: win }
    component Section : Shared.Section { themeWindow: win }
    component Choice : SetupWidgets.Choice { themeWindow: win; setupBackend: setup }
    component FieldLabel : SetupWidgets.FieldLabel { themeWindow: win }
    component Hint : SetupWidgets.Hint { themeWindow: win }
    component Rule : SetupWidgets.Rule { themeWindow: win }
    component Info : SetupWidgets.Info { themeWindow: win }
    component Heading : ColumnLayout {
        property string label: ""
        property string description: ""
        Layout.fillWidth: true; spacing: 5
        Head { text: parent.label; Layout.fillWidth: true; font.pixelSize: 28; color: win.solar.ink }
        Hint { text: parent.description; font.pixelSize: 14; color: win.solar.muted }
    }
    ThemeTransition {
        id: themeTransition
        objectName: "themeTransition"
        anchors.fill: setupScene
        scene: setupScene
        incoming: setup.appearance
        motion: win.form.skyMotion !== false && win.visible && win.visibility !== Window.Minimized
        onPaletteReady: function(value) { win.theme = value }
    }
    Item {
        id: setupScene
        anchors.fill: parent
        layer.enabled: win.modalBlur && GraphicsInfo.api !== GraphicsInfo.Software && GraphicsInfo.api !== GraphicsInfo.Unknown
        // Full-size source texture, moderate blur, and a separate translucent tint.
        layer.smooth: true
        layer.effect: MultiEffect { blurEnabled: true; blurMax: 28; blur: .82; autoPaddingEnabled: false }
    SkyScene {
        objectName: "setupSkyScene"
        anchors.fill: parent; skyState: win.solar
        motion: win.form.skyMotion !== false; lightning: win.form.lightning !== false
        running: win.visible && win.visibility !== Window.Minimized
        weatherOverride: win.form.step === 6 && pageLoader.item ? pageLoader.item.weatherPreview : null
    }
    Item {
        id: setupLayout
        anchors.fill: parent
        anchors.margins: 14
        // Anchor the two panes explicitly: neither pane's implicit size can
        // consume the space reserved for the other (including at high DPI).
        ColumnLayout {
            id: navigation
            objectName: "setupNavigation"
            anchors.left: parent.left; anchors.leftMargin: 8
            anchors.top: parent.top; anchors.topMargin: 10
            anchors.bottom: exitFooter.top; anchors.bottomMargin: 12
            width: parent.width >= 950 ? 236 : 218
            spacing: setupLayout.height < 600 ? 6 : 7
            RowLayout {
                Layout.fillWidth: true; spacing: 10
                JIcon { symbol: "sun"; Layout.preferredWidth: 43; Layout.preferredHeight: 43; sourceSize: Qt.size(64, 64) }
                ColumnLayout { Layout.fillWidth: true; spacing: 1
                    Head { text: "Estudio"; color: win.solar.ink; font.pixelSize: 25 }
                    Small { text: "Configuración inicial"; color: win.solar.muted }
                    Small { objectName: "setupSolarPhase"; text: win.solar.phase; color: win.solar.ink; font.weight: Font.DemiBold }
                }
            }
            Repeater {
                model: win.form.steps
                Rectangle {
                    required property int index; required property string modelData
                    Layout.fillWidth: true; implicitHeight: 38; radius: 13
                    color: index===win.form.step ? win.surface : "transparent"
                    RowLayout {
                        id: stepRow; anchors.fill: parent; anchors.leftMargin: 7; anchors.rightMargin: 7; spacing: 8
                        Rectangle {
                            Layout.preferredWidth: 28; Layout.preferredHeight: 28; Layout.alignment: Qt.AlignVCenter; radius: 14
                            color: index===win.form.step ? win.accent : win.blend(Qt.color(win.solar.top),Qt.color(win.solar.ink),.12)
                            Text { anchors.centerIn: parent; text: index<win.form.step ? "✓" : String(index+1); color: index===win.form.step ? win.accentForeground : win.solar.ink; font.family: monoFont; font.pixelSize: 12; font.bold: true }
                        }
                        Label { Layout.fillWidth: true; Layout.alignment: Qt.AlignVCenter; verticalAlignment: Text.AlignVCenter; text: modelData; color: index===win.form.step ? win.ink : win.solar.ink; wrapMode: Text.Wrap; font.pixelSize: 13; font.weight: index===win.form.step ? Font.DemiBold : Font.Normal }
                    }
                }
            }
            Item { Layout.fillHeight: true }
        }
        // Keep the footer out of the navigation layout's implicit-width
        // negotiation. The help label must wrap inside the reserved sidebar.
        Item {
            id: exitFooter
            objectName: "setupExitFooter"
            anchors.left: navigation.left
            anchors.right: navigation.right; anchors.rightMargin: 12
            anchors.bottom: parent.bottom; anchors.bottomMargin: 8
            height: exitHint.height + 12 + exitButton.height
            Small {
                id: exitHint
                objectName: "setupExitHint"
                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                height: implicitHeight
                text: "Puedes cambiar estos ajustes más adelante."; color: win.solar.muted
            }
            JButton {
                id: exitButton
                objectName: "setupExit"; text: "Salir de la configuración"
                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                height: implicitHeight
                readonly property color raisedFill: win.darkTheme ? win.blend(win.surface, win.ink, .06) : win.surface
                background: Rectangle {
                    id: exitBackground
                    radius: 11
                    color: exitButton.down ? win.blend(exitButton.raisedFill, win.ink, .13) : exitButton.hovered ? win.blend(exitButton.raisedFill, win.ink, .07) : exitButton.raisedFill
                    border.color: exitButton.visualFocus ? win.blue : win.blend(exitBackground.color, win.ink, win.darkTheme ? .32 : .22)
                    border.width: exitButton.visualFocus ? 2 : 0
                    property Item shadowItem: BorderImage {
                        objectName: "setupExitShadow"
                        parent: exitBackground; anchors.fill: parent
                        anchors.leftMargin: -10; anchors.rightMargin: -10
                        anchors.topMargin: -10; anchors.bottomMargin: -14
                        z: -1; opacity: exitButton.down ? .45 : win.solar.dark ? .9 : .65
                        source: "assets/setup-exit-shadow.png"
                        border.left: 24; border.right: 24; border.top: 24; border.bottom: 28
                        horizontalTileMode: BorderImage.Stretch; verticalTileMode: BorderImage.Stretch
                    }
                }
                onClicked: win.close()
            }
        }
        Rectangle {
            id: panel
            objectName: "setupPanel"
            anchors.left: navigation.right; anchors.leftMargin: 12
            anchors.right: parent.right; anchors.rightMargin: 12
            anchors.top: parent.top; anchors.bottom: parent.bottom
            radius: 24
            // Individual cards provide contrast directly over the sky; no second opaque surface.
            color: "transparent"
            ColumnLayout {
                id: panelBody
                anchors.fill: parent; anchors.topMargin: 8; anchors.bottomMargin: 3; spacing: 0
                Flickable {
                    id: scroll
                    objectName: "setupScroll"
                    Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                    layer.enabled: setupFade.active
                    layer.sourceRect: Qt.rect(0, 0, width, height)
                    layer.smooth: true
                    layer.effect: setupFade.effect
                    Layout.leftMargin: 8; Layout.rightMargin: 8
                    contentWidth: width; contentHeight: content.implicitHeight+32
                    readonly property bool hasOverflow: contentHeight > height + 1
                    boundsBehavior: Flickable.StopAtBounds
                    WheelHandler {
                        target: null
                        acceptedDevices: PointerDevice.Mouse
                        acceptedModifiers: Qt.NoModifier
                        orientation: Qt.Vertical
                        enabled: scroll.hasOverflow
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
                    ColumnLayout {
                        id: content; x: 17; y: 14; width: Math.max(0,scroll.width-34); spacing: 18
                        Small { text: "PASO "+("0"+(win.form.step+1)).slice(-2)+" / 09"; font.family: monoFont; color: win.solar.ink }
                        Heading { label: win.form.steps[win.form.step]; description: win.descriptions[win.form.step] }
                        Loader {
                            id: pageLoader; objectName: "setupPage"; Layout.fillWidth: true
                            enabled: !win.form.busy
                            sourceComponent: [welcomePage,profilePage,schedulePage,micPage,transcriptionPage,aiPage,appearancePage,systemPage,finishPage][win.form.step]
                            onSourceComponentChanged: { scroll.cancelFlick(); scroll.contentY=0 }
                        }
                    }
                }
                ScrollEdgeFade {
                    id: setupFade
                    objectName: "setupScrollFade"
                    viewport: scroll
                }
                Rectangle {
                    Layout.fillWidth: true; Layout.leftMargin: 8; Layout.rightMargin: 8
                    radius: 10; color: win.paper; visible: win.form.status!=="" || win.form.busy; implicitHeight: statusRow.implicitHeight+14
                    RowLayout { id: statusRow; anchors.fill: parent; anchors.margins: 7; anchors.leftMargin: 24; anchors.rightMargin: 24
                        BusyIndicator { running: win.form.busy && !((win.form.workerKind === "mics" && !win.form.micsChecked) || (win.form.workerKind === "hardware" && !win.form.hardwareChecked) || (win.form.workerKind === "chatModels" && !win.form.chatModels.length)); visible: running; Layout.preferredWidth: 26; Layout.preferredHeight: 26 }
                        Small { objectName: "setupStatus"; Layout.fillWidth: true; text: win.form.status; color: win.form.error ? win.dangerColor : win.ink }
                    }
                }
                Rectangle {
                    Layout.fillWidth: true; Layout.margins: 8
                    radius: 14; color: win.surface
                    implicitHeight: footerControls.implicitHeight+18
                    RowLayout {
                        id: footerControls
                        anchors.fill: parent; anchors.margins: 9; spacing: 10
                    JButton { objectName: "setupBack"; text: "Anterior"; enabled: win.form.step>0 && !win.form.busy; onClicked: setup.advance(-1) }
                    Item {
                        Layout.fillWidth: true; Layout.minimumWidth: 0; implicitHeight: 4
                        RowLayout {
                            anchors.fill: parent; spacing: 4; visible: parent.width >= 45
                            Repeater { model: 9; Rectangle { required property int index; Layout.fillWidth: true; Layout.minimumWidth: 1; Layout.maximumWidth: 22; implicitHeight: 4; radius: 2; color: index<=win.form.step ? win.accent : win.line } }
                        }
                    }
                    JButton { objectName: "setupSkip"; text: "Ya lo haré luego"; subtle: true; visible: win.form.step>0 && win.form.step<8; enabled: !win.form.busy; onClicked: setup.skip() }
                    JButton { objectName: "setupNext"; text: win.form.step===8 ? "Empezar a utilizar Estudio" : "Continuar"; primary: true; enabled: !win.form.busy; onClicked: setup.advance(1) }
                    }
                }
            }
        }
        // A real sibling of the panel, not a child of the clipped Flickable.
        // Attach after creation, once the visual parent is established, so
        // Qt will retain this parent and leave the geometry under our control.
        ScrollBar {
            id: setupBar
            objectName: "setupExternalScrollBar"
            orientation: Qt.Vertical
            // Center in the full gutter, including the outer layout margin.
            x: panel.x + panel.width + (win.contentItem.width - setupLayout.x - panel.x - panel.width - width) / 2
            // scroll.y is relative to panelBody, not panel.
            y: panel.y + panelBody.y + scroll.y + 6
            height: Math.max(0, scroll.height - 12)
            width: 12; padding: 1.5; z: 2
            hoverEnabled: true; interactive: true
            policy: scroll.hasOverflow ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
            visible: scroll.hasOverflow
            contentItem: Rectangle { objectName: "setupScrollThumb"; implicitWidth: 9; radius: width/2; color: win.theme.scrollAccent; opacity: setupBar.pressed || setupBar.hovered || setupBar.active ? 1 : .78 }
            background: Item { Rectangle { objectName: "setupScrollTrack"; anchors.horizontalCenter: parent.horizontalCenter; anchors.top: parent.top; anchors.bottom: parent.bottom; width: 10; radius: 5; color: win.theme.scrollTrackInk; opacity: setupBar.hovered || setupBar.pressed ? win.theme.scrollTrackActiveOpacity : win.theme.scrollTrackOpacity } }
        }
        Component.onCompleted: scroll.ScrollBar.vertical = setupBar
    }
    } // setupScene
    Component {
        id: welcomePage
        SetupPages.WelcomePage {
            windowContext: win; setupBackend: setup
            headingFont: displayFont; buttonFont: uiFont; clockFont: monoFont
        }
    }
    Component {
        id: profilePage
        SetupPages.ProfilePage {
            windowContext: win; setupBackend: setup
            headingFont: displayFont; buttonFont: uiFont; clockFont: monoFont
        }
    }
    Component {
        id: schedulePage
        SetupPages.SchedulePage {
            windowContext: win; setupBackend: setup
            headingFont: displayFont; buttonFont: uiFont; clockFont: monoFont
        }
    }
    Component {
        id: micPage
        SetupPages.MicrophonePage {
            windowContext: win; setupBackend: setup
            headingFont: displayFont; buttonFont: uiFont; clockFont: monoFont
        }
    }
    Component {
        id: transcriptionPage
        SetupPages.TranscriptionPage {
            windowContext: win; setupBackend: setup
            headingFont: displayFont; buttonFont: uiFont; clockFont: monoFont
        }
    }
    Component {
        id: aiPage
        SetupPages.ProviderPage {
            windowContext: win; setupBackend: setup
            headingFont: displayFont; buttonFont: uiFont; clockFont: monoFont
        }
    }
    Component {
        id: appearancePage
        SetupPages.AppearancePage {
            windowContext: win; setupBackend: setup
            headingFont: displayFont; buttonFont: uiFont; clockFont: monoFont
        }
    }
    Component {
        id: systemPage
        SetupPages.SystemPage {
            windowContext: win; setupBackend: setup
            headingFont: displayFont; buttonFont: uiFont; clockFont: monoFont
        }
    }
    Component {
        id: finishPage
        SetupPages.FinishPage {
            windowContext: win; setupBackend: setup
            headingFont: displayFont; buttonFont: uiFont; clockFont: monoFont
        }
    }
    JDialog {
        id: subjectEdit; property string sid: ""; property string chosenColor: "#2563EB"
        modal: true; anchors.centerIn: Overlay.overlay; width: 420; title: sid ? "Editar asignatura" : "Nueva asignatura"
        contentItem: ColumnLayout { spacing: 10
            FieldLabel { text: "Nombre" } JField { id: subjectName; Layout.fillWidth: true; maximumLength: 120; placeholderText: "Ej. Programación avanzada" }
            FieldLabel { text: "Color" }
            Flow { Layout.fillWidth: true; spacing: 7
                Repeater { model: win.form.colors
                    Button { id: colorChoice; required property string modelData; width: 30; height: 30; Accessible.name: "Color "+modelData; background: Rectangle { radius: 15; color: colorChoice.modelData; border.color: subjectEdit.chosenColor===colorChoice.modelData ? win.ink : "transparent"; border.width: 3 } onClicked: subjectEdit.chosenColor=modelData }
                }
            }
            Hint { text: win.form.error ? win.form.status : ""; visible: text!==""; color: win.dangerColor }
            RowLayout { Layout.fillWidth: true
                JButton { text: "Eliminar"; danger: true; visible: subjectEdit.sid!==""; onClicked: { if(setup.removeSubject(subjectEdit.sid)) subjectEdit.close() } }
                Item { Layout.fillWidth: true }
                JButton { text: "Cancelar"; onClicked: subjectEdit.close() }
                JButton { text: "Guardar"; primary: true; enabled: subjectName.text.trim()!==""; onClicked: { if(setup.saveSubject(subjectEdit.sid,subjectName.text,subjectEdit.chosenColor)) subjectEdit.close() } }
            }
        }
        footer: Item { implicitHeight: 0 }
        onOpened: subjectName.forceActiveFocus()
    }
    JDialog {
        id: slotEdit; property int slotIndex: -1
        modal: true; anchors.centerIn: Overlay.overlay; width: 440; title: slotIndex<0 ? "Añadir clase al horario" : "Editar franja"
        contentItem: ColumnLayout { spacing: 10
            FieldLabel { text: "Día" } JCombo { id: slotDay; model: win.dayNames; Layout.fillWidth: true }
            FieldLabel { text: "Asignatura" } JCombo { id: slotSubject; model: win.form.subjects; textRole: "name"; valueRole: "id"; Layout.fillWidth: true }
            RowLayout { Layout.fillWidth: true
                ColumnLayout { Layout.fillWidth: true; FieldLabel { text: "Inicio" } JField { id: slotStart; Layout.fillWidth: true; maximumLength: 5 } }
                ColumnLayout { Layout.fillWidth: true; FieldLabel { text: "Fin" } JField { id: slotEnd; Layout.fillWidth: true; maximumLength: 5 } }
            }
            FieldLabel { text: "Aula (opcional)" } JField { id: slotRoom; Layout.fillWidth: true; maximumLength: 120 }
            Hint { text: win.form.error ? win.form.status : ""; visible: text!==""; color: win.dangerColor }
            RowLayout { Layout.fillWidth: true
                JButton { text: "Eliminar"; danger: true; visible: slotEdit.slotIndex>=0; onClicked: { if(setup.removeSlot(slotEdit.slotIndex)) slotEdit.close() } }
                Item { Layout.fillWidth: true }
                JButton { text: "Cancelar"; onClicked: slotEdit.close() }
                JButton { text: "Guardar"; primary: true; onClicked: { if(setup.saveSlot(slotEdit.slotIndex,win.dayKeys[slotDay.currentIndex],slotStart.text,slotEnd.text,slotSubject.currentValue||"",slotRoom.text)) slotEdit.close() } }
            }
        }
        footer: Item { implicitHeight: 0 }
    }
    JDialog {
        id: schedulePromptDialog; objectName: "setupSchedulePromptDialog"
        modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(650,win.width-40); title: "Prompt para importar el horario"
        contentItem: ColumnLayout { spacing: 10
            Body { Layout.fillWidth: true; text: "Copia estas instrucciones y adjunta tu horario a la IA." }
            ScrollView { Layout.fillWidth: true; Layout.preferredHeight: 200
                JArea { objectName: "setupSchedulePromptText"; text: setup.schedulePrompt; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap }
            }
            RowLayout { Layout.fillWidth: true; Item { Layout.fillWidth: true }
                JButton { text: "Cerrar"; onClicked: schedulePromptDialog.close() }
                JButton { text: "Copiar prompt"; primary: true; onClicked: { setup.copyPrompt(); schedulePromptDialog.close() } }
            }
        }
        footer: Item { implicitHeight: 0 }
    }
    JDialog {
        id: importDialog; objectName: "setupImportScheduleDialog"; modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(650,win.width-40); title: "Importar horario"
        contentItem: ColumnLayout { spacing: 10
            Body { Layout.fillWidth: true; text: "Pega el JSON de tu horario o pide a Claude o ChatGPT que lea una captura. Se añadirán únicamente las franjas nuevas si son válidas." }
            Flow { Layout.fillWidth: true; spacing: 6
                JButton { text: "Copiar prompt"; onClicked: setup.copyPrompt() }
                JButton { text: "ChatGPT"; onClicked: Qt.openUrlExternally("https://chatgpt.com/") }
                JButton { text: "Claude"; onClicked: Qt.openUrlExternally("https://claude.ai/") }
                JButton { text: "Abrir archivo JSON"; onClicked: { if(setup.importFile()) importDialog.close() } }
            }
            ScrollView { Layout.fillWidth: true; Layout.preferredHeight: 180; JArea { id: importText; objectName: "setupImportScheduleText"; wrapMode: TextEdit.Wrap; font.family: monoFont; placeholderText: "Pega aquí el JSON…" } }
            Hint { text: win.form.error ? win.form.status : ""; visible: text!==""; color: win.dangerColor }
            RowLayout { Layout.fillWidth: true; Item { Layout.fillWidth: true } JButton { text: "Cancelar"; onClicked: importDialog.close() } JButton { objectName: "setupConfirmScheduleImport"; text: "Importar"; primary: true; enabled: importText.text.trim()!==""; onClicked: { if(setup.importSchedule(importText.text)) { importText.clear(); importDialog.close() } } } }
        }
        footer: Item { implicitHeight: 0 }
    }
    JDialog {
        id: exitConfirm; objectName: "setupExitConfirm"
        title: "¿Salir de la configuración?"; modal: true; anchors.centerIn: Overlay.overlay; width: Math.min(460,win.width-40); standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: win.form.existing ? "Los cambios que no hayas confirmado no se aplicarán." : "Guardaremos un borrador de tus preferencias para que puedas continuar más adelante." }
        onAccepted: { win.confirmedClose = true; win.close() }
    }
    JDialog {
        id: accelerationConfirm; property string kind: ""; title: "Preparar aceleración"; modal: true; anchors.centerIn: Overlay.overlay; width: 460; standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Se descargarán bibliotecas y/o modelos de varios cientos de MB o GB. Puedes hacerlo más adelante. ¿Continuar?" }
        onAccepted: setup.installAcceleration(kind)
    }
    JDialog {
        id: locationConfirm; title: "Ubicación aproximada"; modal: true; anchors.centerIn: Overlay.overlay; width: 460; standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Body { text: "Se consultará un servicio externo que estima tu ciudad a partir de tu IP. ¿Continuar?" }
        onAccepted: setup.detectLocation()
    }
}
