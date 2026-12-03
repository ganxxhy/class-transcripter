import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Effects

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
    component JIcon : Image {
        property string symbol: "home"
        property color tint: win.blue
        source: symbol ? "image://jornada-icons/"+symbol+"/"+String(tint).slice(1) : ""
        readonly property int rasterSize: symbol === "github" ? 32 : 22
        sourceSize: Qt.size(rasterSize, rasterSize)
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
        readonly property int symbolSize: symbol === "github" ? 22 : 16
        readonly property color buttonFill: !enabled ? win.disabledColor : primary ? (down ? win.accentPressed : hovered ? win.accentHover : win.accent) : down ? win.secondaryPressed : hovered ? win.secondaryHover : subtle ? "transparent" : win.secondaryColor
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
            JIcon { symbol: action.symbol; visible: action.symbol !== ""; tint: action.primary ? action.buttonInk : !action.enabled ? win.mute : action.danger ? win.dangerColor : win.controlInk; Layout.preferredWidth: action.symbolSize; Layout.preferredHeight: action.symbolSize; Layout.alignment: Qt.AlignVCenter }
            Label { objectName: "buttonLabel"; text: action.text; color: action.buttonInk; font: action.font; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; Layout.fillWidth: true; textFormat: Text.PlainText }
        }
        background: Rectangle {
            radius: 11
            color: action.buttonFill
            border.color: action.visualFocus ? win.controlInk : "transparent"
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
        background: Rectangle { radius: 11; color: win.paper; border.color: area.activeFocus ? win.blue : win.inputBorder; border.width: area.activeFocus ? 2 : 1 }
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
        background: Rectangle { radius: 9; color: check.enabled && check.hovered ? win.hoverColor : "transparent" }
    }
    component DesktopSwitch : Switch {
        id: desktopSwitch
        property string preference: ""
        Layout.fillWidth: true
        spacing: 10; padding: 2; implicitHeight: Math.max(34, contentItem.implicitHeight+4)
        opacity: enabled ? 1 : .55
        onToggled: if (preference) setup.setValue(preference, checked)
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
    component JCombo : ComboBox {
        id: combo
        property var disabledIndexes: []
        function optionAvailable(i) { return disabledIndexes.indexOf(i) === -1 }
        implicitHeight: 40; leftPadding: 12; rightPadding: 34
        contentItem: Label { text: combo.displayText; font: combo.font; color: combo.enabled && combo.optionAvailable(combo.currentIndex) ? win.ink : win.mute; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
        indicator: Chevron {
            x: combo.width-width-13; y: (combo.height-height)/2
            strokeColor: win.mute
        }
        opacity: enabled ? 1 : .55
        background: Rectangle {
            radius: 11
            color: !combo.enabled ? win.disabledColor : combo.down || combo.popup.visible ? win.pressedColor : combo.hovered ? win.hoverColor : win.controlColor
            // No persistent outline; retain the keyboard-only focus indicator.
            border.color: win.controlInk; border.width: combo.visualFocus ? 2 : 0
        }
        delegate: ItemDelegate {
            id: option
            required property int index
            width: ListView.view ? ListView.view.width : combo.width-8
            enabled: combo.optionAvailable(index)
            opacity: enabled ? 1 : .55
            text: combo.textAt(index); implicitHeight: 36; highlighted: enabled && combo.highlightedIndex===index
            contentItem: Label { text: option.text; color: option.enabled ? win.ink : win.mute; font: combo.font; elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter }
            background: Rectangle {
                radius: 0
                topLeftRadius: option.index === 0 ? 9 : 0
                topRightRadius: topLeftRadius
                bottomLeftRadius: option.index === combo.count - 1 ? 9 : 0
                bottomRightRadius: bottomLeftRadius
                color: !option.enabled ? "transparent" : option.highlighted || option.hovered ? win.theme.menuHover : option.index === combo.currentIndex ? win.theme.menuSelected : "transparent"
            }
        }
        popup: Popup {
            popupType: Popup.Item
            y: combo.height+4; width: combo.width; padding: 4
            height: Math.min(280, list.contentHeight+8, win.height-50)
            contentItem: ListView { id: list; clip: true; model: combo.popup.visible ? combo.delegateModel : null; currentIndex: combo.highlightedIndex; ScrollIndicator.vertical: ScrollIndicator {} }
            background: Rectangle { radius: 13; color: win.theme.menu; border.width: 0 }
        }
    }
    component JSpin : SpinBox {
        id: spin
        implicitWidth: 168; implicitHeight: 40
        leftPadding: 40; rightPadding: 40; topPadding: 2; bottomPadding: 2
        opacity: enabled ? 1 : .55
        background: Item {
            // Only the editable number is outlined, like other text fields.
            Rectangle {
                x: spin.leftPadding; y: 2
                width: Math.max(0, parent.width-spin.leftPadding-spin.rightPadding)
                height: parent.height-4; radius: 9
                color: spin.enabled ? win.surface : win.disabledColor
                border.color: spin.activeFocus ? win.blue : win.inputBorder
                border.width: spin.activeFocus ? 2 : 1
            }
        }
        contentItem: TextInput {
            text: spin.textFromValue(spin.value,spin.locale); color: win.ink
            selectionColor: win.accent; selectedTextColor: win.accentForeground
            horizontalAlignment: Qt.AlignHCenter; verticalAlignment: Qt.AlignVCenter
            readOnly: !spin.editable; validator: spin.validator
            inputMethodHints: Qt.ImhFormattedNumbersOnly
            font: spin.font; clip: true
        }
        up.indicator: Rectangle {
            x: spin.width-width; y: 2; width: 34; height: spin.height-4; radius: 9
            color: spin.up.pressed ? win.pressedColor : spin.up.hovered ? win.hoverColor : win.controlColor
            opacity: spin.enabled && spin.value < spin.to ? 1 : .45
            Text { anchors.centerIn: parent; text: "+"; color: win.controlInk; font.pixelSize: 20; font.weight: Font.DemiBold }
        }
        down.indicator: Rectangle {
            x: 0; y: 2; width: 34; height: spin.height-4; radius: 9
            color: spin.down.pressed ? win.pressedColor : spin.down.hovered ? win.hoverColor : win.controlColor
            opacity: spin.enabled && spin.value > spin.from ? 1 : .45
            Text { anchors.centerIn: parent; text: "−"; color: win.controlInk; font.pixelSize: 20; font.weight: Font.DemiBold }
        }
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
            Rule { visible: advanced.expanded }
            ColumnLayout { id: advancedBody; Layout.fillWidth: true; spacing: 10; visible: advanced.expanded }
        }
    }
    component SkeletonBlock : Rectangle {
        id: skeleton
        property int lines: 4
        Layout.fillWidth: true
        implicitHeight: 20 + lines*30
        radius: 14
        color: win.paper
        // Keep the panel background stable; only the placeholder lines pulse.
        property real pulse: 0
        SequentialAnimation on pulse {
            loops: Animation.Infinite
            running: skeleton.visible && win.visible && win.visibility !== Window.Minimized
            NumberAnimation { from: 0; to: 1; duration: 1050; easing.type: Easing.InOutSine }
            NumberAnimation { from: 1; to: 0; duration: 1050; easing.type: Easing.InOutSine }
        }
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
                    color: win.blend(win.paper, win.line, 0.32 + skeleton.pulse * 0.15)
                }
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
        Overlay.modal: Rectangle { color: win.darkTheme ? "#99152237" : "#99F0F5FC" }
        Component.onCompleted: {
            var ok = standardButton(Dialog.Ok); if (ok) ok.text = "Aceptar"
            var save = standardButton(Dialog.Save); if (save) save.text = "Guardar"
            var cancel = standardButton(Dialog.Cancel); if (cancel) cancel.text = "Cancelar"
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
    component Card : Rectangle {
        id: card
        default property alias content: body.data
        property int inset: 20
        color: Qt.rgba(win.surface.r,win.surface.g,win.surface.b,win.effectiveCardOpacity); radius: 18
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
    component Choice : JCombo {
        property string setting: ""
        property var selected: null
        Layout.fillWidth: true
        textRole: "label"; valueRole: "value"
        currentIndex: win.indexOf(model,selected,"value")
        onActivated: function(index) {
            if (optionAvailable(index)) setup.setValue(setting,currentValue)
            else currentIndex=win.indexOf(model,selected,"value")
        }
    }
    component FieldLabel : Body { font.weight: Font.DemiBold; Layout.fillWidth: true }
    component Hint : Small { Layout.fillWidth: true }
    component Rule : Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: win.line }
    component Info : Rectangle {
        id: info
        property string message: ""
        property string symbol: "doc"
        property bool warning: false
        Layout.fillWidth: true; radius: 14
        color: win.blend(win.paper,warning ? Qt.color("#F08C00") : win.accent,.09)
        implicitHeight: infoRow.implicitHeight+26
        RowLayout {
            id: infoRow; anchors.fill: parent; anchors.margins: 13; spacing: 10
            JIcon { symbol: info.symbol; tint: info.warning ? win.dangerColor : win.blue; Layout.preferredWidth: 22; Layout.preferredHeight: 22; Layout.alignment: Qt.AlignTop }
            Body { text: info.message; Layout.fillWidth: true }
        }
    }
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
        motion: win.form.skyMotion !== false; lightning: !!win.form.lightning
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
        ColumnLayout {
            spacing: win.cardSpacing
            Rectangle {
                Layout.fillWidth: true; implicitHeight: 154; radius: 18; color: Qt.rgba(win.surface.r,win.surface.g,win.surface.b,win.effectiveCardOpacity)
                RowLayout { anchors.fill: parent; anchors.margins: 20; spacing: 18
                    JIcon { symbol: "sun"; Layout.preferredWidth: 78; Layout.preferredHeight: 78; sourceSize: Qt.size(112, 112) }
                    ColumnLayout { Layout.fillWidth: true; spacing: 8
                        Head { Layout.fillWidth: true; text: "Tus clases, organizadas."; font.pixelSize: 26 }
                        Body { Layout.fillWidth: true; text: "Graba, transcribe y convierte tus clases en apuntes con Estudio." }
                    }
                }
            }
            Card { Layout.fillWidth: true; Section { symbol: "mic"; label: "Transcripción local" } Hint { text: "El audio se procesa en tu equipo. Solo se conserva si decides guardar las grabaciones." } }
            Card { Layout.fillWidth: true; Section { symbol: "doc"; label: "Inteligencia artificial opcional" } Hint { text: "Si eliges un servicio externo, el texto puede enviarse al proveedor y consumir sus límites o créditos." } }
            Info { symbol: "shield-alert"; warning: true; message: "Antes de grabar, asegúrate de contar con permiso del profesorado y cumplir las normas de tu universidad. Estudio te pedirá confirmación antes de activar la escucha." }
            Hint { text: "Puedes saltar pasos, cerrar el asistente y retomarlo después. Todo se puede modificar desde Ajustes."; color: win.solar.muted }
        }
    }
    Component {
        id: profilePage
        ColumnLayout { spacing: win.cardSpacing
            Card {
                Layout.fillWidth: true
                Section { symbol: "book"; label: "Tu perfil" }
                RowLayout { Layout.fillWidth: true; spacing: 14
                    Rectangle { Layout.preferredWidth: 70; Layout.preferredHeight: 70; radius: 35; color: win.selectedColor
                        Image { anchors.fill: parent; source: win.form.avatar; visible: win.form.avatar!==""; fillMode: Image.PreserveAspectFit }
                        Head { anchors.centerIn: parent; visible: !win.form.avatar; text: win.form.name.trim().slice(0,1).toUpperCase() || "?"; color: win.blue }
                    }
                    ColumnLayout { Layout.fillWidth: true; JButton { text: "Elegir foto"; onClicked: setup.chooseAvatar() } Hint { text: "Opcional · Se guarda localmente." } }
                }
                FieldLabel { text: "Nombre" }
                JField { objectName: "setupName"; Layout.fillWidth: true; placeholderText: "Cómo quieres que te llamemos"; text: win.form.name; maximumLength: 120; onTextEdited: setup.setValue("name",text) }
                FieldLabel { text: "Estudios" }
                JField { Layout.fillWidth: true; placeholderText: "Ej. Ingeniería informática"; text: win.form.studies; maximumLength: 160; onTextEdited: setup.setValue("studies",text) }
            }
        }
    }
    Component {
        id: schedulePage
        ColumnLayout {
            spacing: win.cardSpacing
            Card {
                Layout.fillWidth: true
                Section { symbol: "doc"; label: "Importar asignaturas y horario con IA" }
                Hint { text: "Copia el prompt, abre tu IA y adjunta una captura o documento con tu horario. Después pega el JSON que genere para añadir las asignaturas y franjas." }
                Flow {
                    Layout.fillWidth: true; spacing: 7
                    JButton { objectName: "setupCopySchedulePrompt"; text: "Copiar prompt"; primary: true; onClicked: setup.copyPrompt() }
                    JButton { objectName: "setupViewSchedulePrompt"; text: "Ver prompt"; onClicked: schedulePromptDialog.open() }
                    JButton { objectName: "setupOpenChatGPT"; text: "ChatGPT"; symbol: "arrow"; onClicked: Qt.openUrlExternally("https://chatgpt.com/") }
                    JButton { objectName: "setupOpenClaude"; text: "Claude"; symbol: "arrow"; onClicked: Qt.openUrlExternally("https://claude.ai/") }
                }
                Flow {
                    Layout.fillWidth: true; spacing: 7
                    JButton { objectName: "setupPasteSchedule"; text: "Pegar JSON"; onClicked: importDialog.open() }
                    JButton { objectName: "setupImportScheduleFile"; text: "Abrir archivo JSON"; onClicked: setup.importFile() }
                }
                Hint { text: "También puedes crear o editar las asignaturas y el horario manualmente. La importación no elimina lo que ya tienes." }
            }
            Card {
                Layout.fillWidth: true
                Section { symbol: "book"; label: "Asignaturas" }
                Flow {
                    Layout.fillWidth: true; spacing: 7
                    Repeater { model: win.form.subjects
                        Button {
                            id: subjectChip
                            required property var modelData
                            text: modelData.name; implicitHeight: 34; leftPadding: 12; rightPadding: 12; topPadding: 5; bottomPadding: 5
                            background: Rectangle { radius: 17; color: win.blend(win.surface, Qt.color(subjectChip.modelData.color), subjectChip.hovered ? .25 : .14); border.color: subjectChip.visualFocus ? win.blue : "transparent"; border.width: subjectChip.visualFocus ? 2 : 0 }
                            contentItem: RowLayout {
                                spacing: 7
                                Rectangle { width: 10; height: 10; radius: 5; color: subjectChip.modelData.color }
                                Label { text: subjectChip.text; color: win.ink; font.weight: Font.DemiBold; font.pixelSize: 13; elide: Text.ElideRight; Layout.maximumWidth: 200 }
                            }
                            onClicked: win.editSubject(modelData)
                        }
                    }
                    JButton { text: "+ Añadir asignatura"; primary: !win.form.subjects.length; onClicked: win.editSubject(null) }
                }
                Hint { text: "Pulsa una asignatura para cambiar su nombre o color." }
            }
            Card {
                id: calendarCard; Layout.fillWidth: true; inset: 14
                property int startHour: { var h=8; for(var i=0;i<win.form.schedule.length;i++) h=Math.min(h,Math.floor(win.form.schedule[i].startMin/60)); return h }
                property int endHour: { var h=20; for(var i=0;i<win.form.schedule.length;i++) h=Math.max(h,Math.ceil(win.form.schedule[i].endMin/60)); return h }
                property int hourHeight: 34
                RowLayout { Layout.fillWidth: true
                    Section { symbol: "calendar"; label: "Semana habitual"; Layout.fillWidth: true }
                    JButton { text: "Añadir clase"; primary: true; onClicked: win.editSlot(null) }
                }
                Hint { text: "Pulsa un hueco libre para añadir una clase, o una franja para editarla." }
                RowLayout { Layout.fillWidth: true; spacing: 3
                    Item { Layout.preferredWidth: 40; implicitHeight: 30 }
                    Repeater { model: 7
                        Rectangle { required property int index; Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 30; radius: 8; color: index===win.form.todayIndex ? win.selectedColor : win.paper
                            Label { anchors.centerIn: parent; text: win.dayNames[index].slice(0,3); color: win.ink; font.weight: Font.DemiBold; font.pixelSize: 12 }
                        }
                    }
                }
                RowLayout { Layout.fillWidth: true; spacing: 3
                    Item { Layout.preferredWidth: 40; Layout.preferredHeight: (calendarCard.endHour-calendarCard.startHour)*calendarCard.hourHeight
                        Repeater { model: calendarCard.endHour-calendarCard.startHour
                            Label { required property int index; y: index*calendarCard.hourHeight+4; text: ("0"+(calendarCard.startHour+index)).slice(-2)+":00"; color: win.mute; font.family: monoFont; font.pixelSize: 10 }
                        }
                    }
                    Repeater { model: 7
                        Rectangle {
                            id: dayColumn; required property int index; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.preferredHeight: (calendarCard.endHour-calendarCard.startHour)*calendarCard.hourHeight
                            color: index===win.form.todayIndex ? win.blend(win.paper,win.accent,.09) : win.paper; radius: 7; clip: true
                            Repeater { model: calendarCard.endHour-calendarCard.startHour
                                Rectangle { required property int index; width: dayColumn.width; height: 1; y: index*calendarCard.hourHeight; color: win.line }
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: function(mouse) { win.editSlot(null,dayColumn.index,Math.min(23,calendarCard.startHour+Math.floor(mouse.y/calendarCard.hourHeight))) } }
                            Repeater { model: win.form.schedule.filter(function(slot){return slot.dayIndex===dayColumn.index})
                                Button {
                                    id: slotButton; required property var modelData
                                    x: 2; width: dayColumn.width-4; y: (modelData.startMin-calendarCard.startHour*60)/60*calendarCard.hourHeight+1
                                    height: Math.max(12,(modelData.endMin-modelData.startMin)/60*calendarCard.hourHeight-2); padding: 5
                                    Accessible.name: modelData.subject+" "+modelData.start+" a "+modelData.end
                                    background: Rectangle { radius: 6; color: win.blend(win.surface,Qt.color(slotButton.modelData.color),(win.darkTheme ? .23 : .18) + (slotButton.down ? .08 : slotButton.hovered ? .04 : 0)); border.color: slotButton.visualFocus ? win.blue : "transparent"; border.width: slotButton.visualFocus ? 2 : 0
                                        Rectangle { anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom; width: 3; radius: 2; color: slotButton.modelData.color }
                                    }
                                    contentItem: Label { text: slotButton.modelData.subject; color: win.ink; font.pixelSize: 11; font.weight: Font.DemiBold; elide: Text.ElideRight; wrapMode: Text.Wrap; maximumLineCount: 2; verticalAlignment: Text.AlignVCenter }
                                    onClicked: win.editSlot(modelData)
                                    ToolTip.visible: hovered; ToolTip.text: modelData.subject+" · "+modelData.start+"–"+modelData.end+(modelData.room?" · "+modelData.room:"")
                                }
                            }
                        }
                    }
                }
            }
            Info { symbol: "calendar"; message: win.form.scheduleValid ? "Horario preparado. Podrás activar la escucha automática en el paso siguiente." : "Puedes continuar sin horario. La escucha automática permanecerá desactivada hasta que añadas alguna franja válida." }
        }
    }
    Component {
        id: micPage
        ColumnLayout { spacing: win.cardSpacing
            Card { Layout.fillWidth: true
                Section { symbol: "mic"; label: "Entrada de audio" }
                Hint { text: "Para clases online, podrás elegir audio del sistema o micrófono + sistema al iniciar una grabación manual. La escucha automática utiliza el micrófono. No se activa la captura del sistema durante esta configuración." }
                SkeletonBlock { objectName: "setupMicSkeleton"; lines: 2; visible: win.form.workerKind === "mics" && !win.form.micsChecked }
                Choice { setting: "microphone"; model: win.form.microphones; selected: win.form.microphone; visible: !(win.form.workerKind === "mics" && !win.form.micsChecked); enabled: !win.form.micTesting }
                RowLayout { Layout.fillWidth: true
                    JButton { text: "Detectar micrófonos"; enabled: !win.form.micTesting; onClicked: setup.detectMics() }
                    JButton { objectName: "setupTestMic"; text: win.form.micTesting ? "Terminar prueba" : "Probar micrófono"; primary: true; onClicked: setup.testMic() }
                }
                Rectangle { Layout.fillWidth: true; implicitHeight: 60; radius: 13; color: win.paper
                    RowLayout { anchors.fill: parent; anchors.margins: 12; spacing: 10
                        JIcon { symbol: "mic"; Layout.preferredWidth: 22; Layout.preferredHeight: 22 }
                        RowLayout { Layout.fillWidth: true; spacing: 3
                            Repeater { model: 32
                                Rectangle { required property int index; Layout.fillWidth: true; implicitHeight: 25; radius: 3; color: setup.audioLevel*32>index ? win.accent : win.line; Behavior on color { ColorAnimation { duration: 60 } } }
                            }
                        }
                    }
                }
                Hint { text: win.form.micTesting ? win.form.micName+" · Audio descartado" : "La prueba no guarda ni transcribe audio." }
            }
            Card { Layout.fillWidth: true
                Section { symbol: "settings"; label: "Grabación" }
                DesktopSwitch { preference: "saveAudio"; text: "Conservar el audio de las clases"; checked: win.form.saveAudio }
                Hint { text: "Desactivado por defecto para ahorrar espacio. Las transcripciones se conservan." }
                DesktopSwitch { objectName: "setupAutoListen"; preference: "autoListen"; text: "Activar escucha automática al abrir Estudio"; checked: win.form.autoListen; enabled: win.form.scheduleValid }
                Hint { text: win.form.scheduleValid ? "Se pedirá permiso antes de activar el micrófono." : "Configura un horario antes de activar esta opción." }
                AdvancedOptions {
                    description: "Márgenes de grabación automática (minutos)"
                    GridLayout {
                        Layout.fillWidth: true; columns: width>=535 ? 3 : 1; columnSpacing: 8; rowSpacing: 8
                        Repeater {
                            model: [{key:"startMargin",label:"Antes de clase"},{key:"breakMargin",label:"Descanso"},{key:"endMargin",label:"Después de clase"}]
                            Rectangle {
                                required property var modelData
                                Layout.fillWidth: true; Layout.preferredWidth: 1; radius: 10; color: win.surface
                                implicitHeight: marginFields.implicitHeight+16
                                ColumnLayout {
                                    id: marginFields; anchors.fill: parent; anchors.margins: 8; spacing: 5
                                    Small { text: modelData.label; Layout.alignment: Qt.AlignHCenter }
                                    JSpin { from: 0; to: 120; editable: true; value: win.form[modelData.key]; Layout.fillWidth: true; Layout.maximumWidth: 168; Layout.alignment: Qt.AlignHCenter; onValueModified: setup.setValue(modelData.key,value) }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    Component {
        id: transcriptionPage
        ColumnLayout { spacing: win.cardSpacing
            Card { Layout.fillWidth: true
                Section { symbol: "mic"; label: "Modelo de voz" }
                FieldLabel { text: "Modelo Whisper" }
                Choice { setting: "model"; selected: win.form.model; model: [{value:"auto",label:"Automático · recomendado"},{value:"small",label:"small · aprox. 0,5 GB"},{value:"medium",label:"medium · aprox. 1,5 GB"},{value:"large-v3-turbo",label:"large-v3-turbo · aprox. 1,6 GB"},{value:"large-v3",label:"large-v3 · aprox. 3,1 GB"}] }
                Hint { text: "Estudio comprobará y preparará el modelo al abrirse. Podrás ver el progreso y reintentar si falla." }
                FieldLabel { text: "Dispositivo de transcripción" }
                Choice { setting: "device"; model: win.form.devices; selected: win.form.device }
                Hint { text: "Automático utiliza un acelerador preparado o CPU. Vulkan se selecciona expresamente." }
                AdvancedOptions {
                    description: "Ubicación de los modelos Whisper"
                    Body { Layout.fillWidth: true; text: win.form.modelLocation || "Carpeta de datos de Estudio" }
                    RowLayout {
                        Layout.fillWidth: true
                        JButton { text: "Elegir carpeta"; enabled: !win.form.existing; onClicked: setup.chooseModelLocation(false) }
                        JButton { text: "Restablecer"; subtle: true; enabled: !win.form.existing && !!win.form.modelLocation; onClicked: setup.chooseModelLocation(true) }
                    }
                    Hint { text: win.form.existing ? "Para trasladar modelos existentes, usa Ajustes." : "Se creará una caché privada al preparar el modelo. No se modificarán otras cachés." }
                }
            }
            Card { Layout.fillWidth: true
                RowLayout { Layout.fillWidth: true; Section { symbol: "cpu"; label: "Aceleración de hardware"; Layout.fillWidth: true } JButton { text: "Comprobar hardware"; onClicked: setup.detectHardware() } }
                SkeletonBlock { objectName: "setupHardwareSkeleton"; lines: 3; visible: win.form.workerKind === "hardware" && !win.form.hardwareChecked }
                Hint { visible: !(win.form.workerKind === "hardware" && !win.form.hardwareChecked); text: win.form.hardwareChecked ? "GPU detectadas: "+(win.form.vendors.length ? win.form.vendors.join(", ").toUpperCase() : "ninguna compatible; CPU disponible") : "Detectando aceleradores…" }
                Repeater { model: [{key:"cuda",title:"NVIDIA · CUDA / cuDNN",help:"Bibliotecas opcionales para GPU NVIDIA.",vendor:"nvidia"},{key:"openvino",title:"Intel · OpenVINO",help:"Runtime y modelo para GPU Intel.",vendor:"intel"},{key:"vulkan",title:"AMD / Intel · Vulkan",help:win.form.vulkanText,vendor:"amd"}]
                    ColumnLayout { required property var modelData; Layout.fillWidth: true; spacing: 5; visible: !(win.form.workerKind === "hardware" && !win.form.hardwareChecked)
                        Rule {}
                        RowLayout { Layout.fillWidth: true
                            ColumnLayout { Layout.fillWidth: true; FieldLabel { text: modelData.title } Hint { text: modelData.help || "GPU integrada o dedicada." } }
                            JButton { text: "Preparar"; enabled: win.form.hardwareChecked && (modelData.key==="vulkan" ? win.form.vulkanAvailable && (win.form.vendors.indexOf("amd")>=0 || win.form.vendors.indexOf("intel")>=0) : win.form.vendors.indexOf(modelData.vendor)>=0); onClicked: { accelerationConfirm.kind=modelData.key; accelerationConfirm.open() } }
                        }
                    }
                }
                Hint { text: "Las descargas opcionales pueden ocupar varios GB. Puedes prepararlas más adelante desde Ajustes." }
            }
        }
    }
    Component {
        id: aiPage
        ColumnLayout { spacing: win.cardSpacing
            Card { Layout.fillWidth: true
                Section { symbol: "doc"; label: "Resúmenes automáticos" }
                DesktopSwitch { preference: "autoSummaries"; text: "Generar resúmenes automáticamente"; checked: win.form.autoSummaries }
                Hint { text: "Desactivado por defecto. Si lo activas, se enviará texto al proveedor configurado y puede consumir tokens o cuota." }
            }
            Card { Layout.fillWidth: true
                Section { symbol: "settings"; label: "Proveedor de inteligencia artificial" }
                Choice { id: providerChoice; setting: "provider"; selected: win.form.provider; model: [{value:"off",label:"Sin proveedor de resúmenes"},{value:"chatgpt",label:"Cuenta de ChatGPT"},{value:"claude",label:"Claude API"},{value:"gemini",label:"Gemini API"},{value:"openai",label:"Servidor compatible con OpenAI"}] }
                ColumnLayout { Layout.fillWidth: true; visible: win.form.provider==="chatgpt"
                    JButton { text: "Conectar ChatGPT / consultar modelos"; primary: true; onClicked: setup.connectChat() }
                    SkeletonBlock { objectName: "setupChatModelsSkeleton"; lines: 2; visible: win.form.workerKind === "chatModels" && !win.form.chatModels.length }
                    FieldLabel { text: "Modelos autorizados"; visible: win.form.chatModels.length>0 }
                    Choice { setting: "aiModel"; selected: win.form.aiModel; model: win.form.chatModels; visible: win.form.chatModels.length>0 }
                }
                ColumnLayout { Layout.fillWidth: true; visible: win.form.provider!=="off"
                    FieldLabel { text: "Modelo de IA" }
                    JField { Layout.fillWidth: true; text: win.form.aiModel; placeholderText: "Modelo"; onTextEdited: setup.setValue("aiModel",text) }
                    FieldLabel { text: "URL del servidor"; visible: win.form.provider==="openai" }
                    JField { Layout.fillWidth: true; visible: win.form.provider==="openai"; text: win.form.endpoint; onTextEdited: setup.setValue("endpoint",text); placeholderText: "http://localhost:11434/v1" }
                    FieldLabel { text: "Clave API (si es necesaria)"; visible: win.form.provider!=="chatgpt" }
                    JField { id: keyField; Layout.fillWidth: true; visible: win.form.provider!=="chatgpt"; echoMode: TextInput.Password; placeholderText: "Opcional si ya está configurada"; onTextEdited: setup.setValue("apiKey",text); property string selectedProvider: win.form.provider; onSelectedProviderChanged: text="" }
                }
                Info { message: "No es necesario conectar una cuenta para transcribir tus clases. Puedes configurar el proveedor más adelante." }
                AdvancedOptions {
                    description: "Integración opcional con Claude Desktop (MCP)"
                    DesktopSwitch { preference: "mcpEnabled"; text: "Permitir que Claude Desktop consulte mis clases"; checked: win.form.mcpEnabled; enabled: !win.form.mcp.isolated && !win.form.mcp.invalid && !!win.form.mcp.available }
                    Hint { text: win.form.mcp.isolated ? "No disponible en perfiles aislados." : win.form.mcp.invalid ? "La configuración de Claude no es válida; no se modificará." : !win.form.mcp.available ? "Claude Desktop no detectado." : "Independiente del proveedor de resúmenes. Se aplicará al finalizar; reinicia Claude después." }
                }
            }
        }
    }
    Component {
        id: appearancePage
        ColumnLayout {
            property alias weatherPreview: setupSkyOptions.previewWeather
            property alias cardPreview: setupSkyOptions
            spacing: win.cardSpacing
            Card { objectName: "setupAppearanceCard"; Layout.fillWidth: true
                Section { symbol: "sun"; label: "Tema y color de acento" }
                FieldLabel { text: "Tema" }
                Choice { setting: "theme"; selected: win.form.theme; model: [{value:"sky",label:"Según el cielo"},{value:"system",label:"Según el sistema"},{value:"light",label:"Claro"},{value:"dark",label:"Oscuro"}] }
                FieldLabel { text: "Color de acento" }
                Choice { setting: "accent"; selected: win.form.accent; disabledIndexes: win.theme.systemAccentAvailable ? [] : [2]; model: [{value:"solar",label:"Según el cielo"},{value:"jornada",label:"Azul Jornada"},{value:"system",label:win.theme.systemAccentAvailable?"Según el sistema":"Según el sistema (no disponible)"}] }
                Hint { text: "El asistente recorre un día de Jornada. Si eliges un tema o acento fijo, se aplicará desde ahora; al entrar en Estudio, el cielo seguirá la hora y ubicación reales." }
                FieldLabel { text: "Ubicación aproximada del cielo" }
                Choice { setting: "city"; selected: win.form.city; model: win.form.cities }
                JButton { text: "Detectar ubicación aproximada por IP"; onClicked: locationConfirm.open() }
                Rule {}
                SkyPreferences {
                    id: setupSkyOptions
                    objectName: "setupSkyPreferences"; Layout.fillWidth: true
                    fullBackgroundPreview: true
                    prefs: win.form; colors: win.theme; skyState: win.solar
                    active: win.visible && win.visibility !== Window.Minimized
                    onPreferenceChanged: function(key,value) { setup.setValue(key,value) }
                }
            }
            Card { Layout.fillWidth: true
                Section { symbol: "settings"; label: "Panel de actividad" }
                Choice { objectName: "setupActivityChoice"; setting: "panel"; selected: win.form.panel; model: [{value:"quick",label:"Widget rápido"},{value:"compact",label:"Compacto"}] }
                FieldLabel { text: "Vista previa" }
                RowLayout {
                    Layout.fillWidth: true; spacing: 14
                    Rectangle {
                        // Same sidebar width and insets as the real application.
                        Layout.preferredWidth: 216; Layout.minimumWidth: 216
                        implicitHeight: activityPreview.implicitHeight + 30
                        radius: 15; color: win.sidebar
                        ActivityPanel {
                            id: activityPreview
                            objectName: "setupActivityPreview"
                            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                            anchors.margins: 15; height: implicitHeight
                            paletteData: win.theme; uiFamily: uiFont
                            quick: win.form.panel === "quick"
                            kind: "idle"; activityLabel: "En espera"; description: "Micrófono inactivo"
                            nextClassText: "Próxima franja · Lunes · 09:00\nProgramación"
                            modelText: "Whisper local"
                            primaryText: "Abrir grabadora"; secondaryText: "Activar automático"
                            preview: true
                            property Item shadowItem: SoftShadow { parent: activityPreview; opacity: win.darkTheme ? .65 : .55 }
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true; Layout.alignment: Qt.AlignVCenter; spacing: 7
                        Body { Layout.fillWidth: true; font.weight: Font.DemiBold; text: win.form.panel === "quick" ? "Widget rápido" : "Compacto" }
                        Hint { text: win.form.panel === "quick" ? "Incluye la próxima clase, el motor de transcripción y un acceso directo a la escucha automática." : "Muestra el estado y la acción principal, ocupando menos espacio en la barra lateral." }
                        Hint { text: "Ejemplo visual con datos ficticios. No activa el micrófono ni ejecuta acciones." }
                    }
                }
            }
        }
    }
    Component {
        id: systemPage
        ColumnLayout { spacing: win.cardSpacing
            Card { Layout.fillWidth: true
                Section { symbol: "settings"; label: "Comportamiento de la aplicación" }
                DesktopSwitch { preference: "login"; text: "Iniciar Estudio al iniciar sesión"; checked: win.form.login; enabled: win.form.loginSupported }
                Hint { visible: !win.form.loginSupported; text: win.form.loginIsolated ? "No disponible en instancias aisladas de desarrollo: evita crear registros de inicio de prueba." : "El sistema no permite configurar el inicio automático." }
                FieldLabel { text: "Al iniciar con el sistema" }
                Choice { setting: "startup"; selected: win.form.desktop.startup; enabled: win.form.login; disabledIndexes: win.form.trayAvailable ? [] : [1]; model: [{value:"window",label:"Mostrar ventana"},{value:"tray",label:win.form.trayAvailable?"Iniciar en la bandeja":"Bandeja (no disponible)"},{value:"minimize",label:"Minimizado en la barra de tareas"}] }
                FieldLabel { text: "Al cerrar la ventana" }
                Choice { setting: "close"; selected: win.form.desktop.close; disabledIndexes: win.form.trayAvailable ? [] : [0]; model: [{value:"tray",label:win.form.trayAvailable?"Minimizar a la bandeja":"Bandeja (no disponible)"},{value:"minimize",label:"Minimizar a la barra de tareas"},{value:"exit",label:"Salir de Estudio"},{value:"ask",label:"Preguntar cada vez"}] }
                Hint { text: "Si no hay bandeja compatible, se utilizará la barra de tareas. El inicio de sesión no activa el micrófono." }
            }
            Card { Layout.fillWidth: true
                Section { symbol: "check"; label: "Notificaciones" }
                DesktopSwitch { preference: "notifications"; text: "Notificaciones del sistema"; checked: win.form.desktop.notifications }
                DesktopSwitch { preference: "backgroundOnly"; text: "Notificar solo en segundo plano"; checked: win.form.desktop.backgroundOnly; enabled: win.form.desktop.notifications }
                Repeater { model: [{key:"recording",label:"Inicio y fin de grabación"},{key:"transcription",label:"Transcripciones completadas"},{key:"summary",label:"Resúmenes disponibles"},{key:"upcoming",label:"Avisar de próximas clases"},{key:"error",label:"Errores importantes"},{key:"warning",label:"Advertencias técnicas"}]
                    DesktopSwitch { required property var modelData; preference: modelData.key; text: modelData.label; checked: win.form.desktop.categories[modelData.key]; enabled: win.form.desktop.notifications }
                }
            }
            Card { Layout.fillWidth: true
                Section { symbol: "settings"; label: "Actualizaciones" }
                DesktopSwitch { preference: "checkUpdates"; text: "Comprobar actualizaciones automáticamente"; checked: win.form.desktop.checkUpdates }
                DesktopSwitch { preference: "update"; text: "Notificar nuevas versiones"; checked: win.form.desktop.categories.update }
                DesktopSwitch { preference: "downloadUpdates"; text: "Descargar actualizaciones automáticamente"; checked: win.form.desktop.downloadUpdates }
                Hint { text: "La instalación siempre requiere confirmación. No interrumpe grabaciones ni tareas en curso." }
            }
        }
    }
    Component {
        id: finishPage
        ColumnLayout { spacing: win.cardSpacing
            Rectangle { Layout.fillWidth: true; implicitHeight: 105; color: Qt.rgba(win.surface.r,win.surface.g,win.surface.b,win.effectiveCardOpacity); radius: 17
                RowLayout { anchors.fill: parent; anchors.margins: 16
                    JIcon { symbol: "check"; Layout.preferredWidth: 52; Layout.preferredHeight: 52; sourceSize: Qt.size(64, 64) }
                    ColumnLayout { Layout.fillWidth: true; Head { text: "¡Todo preparado!" } Hint { text: "Puedes revisar cualquier paso o entrar en Estudio." } }
                }
            }
            Card { Layout.fillWidth: true
                Section { symbol: "settings"; label: "Tus preferencias" }
                Repeater { model: [{label:"Perfil",value:win.form.name||"Pendiente"},{label:"Horario",value:win.form.schedule.length ? win.form.schedule.length + (win.form.schedule.length===1 ? " franja" : " franjas") : "Sin franjas programadas"},{label:"Modelo",value:win.form.model+" · "+win.form.device},{label:"Grabaciones automáticas",value:win.form.autoListen?"Activadas":"Desactivadas"},{label:"Resúmenes automáticos",value:win.form.autoSummaries?"Activados":"Desactivados"},{label:"Proveedor",value:win.form.provider==="off"?"Sin proveedor de resúmenes":win.form.provider},{label:"Integración MCP",value:win.form.mcpEnabled?"Activada":"Desactivada"},{label:"Inicio con el sistema",value:win.form.login?"Activado":"Desactivado"},{label:"Actualizaciones",value:win.form.desktop.downloadUpdates?"Descarga automática":"Descarga manual"}]
                    RowLayout { required property var modelData; Layout.fillWidth: true; Body { text: modelData.label; Layout.fillWidth: true } Body { text: modelData.value; color: win.blue; font.weight: Font.DemiBold; Layout.maximumWidth: 220 } }
                }
            }
            Info { symbol: "cpu"; message: "Al entrar, Estudio preparará Whisper. Si has dejado algo pendiente, podrás configurarlo desde Ajustes." }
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
